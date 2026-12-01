package secops

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net"
	"net/mail"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/google/uuid"

	"github.com/pracsphere/prac2fa/internal/securityevent"
)

type Service struct {
	repository *Repository
	events     *securityevent.Repository
}

func NewService(
	repository *Repository,
	events *securityevent.Repository,
) *Service {
	return &Service{
		repository: repository,
		events:     events,
	}
}

func (s *Service) Start(ctx context.Context) {
	if !workerEnabled() {
		log.Printf("secops worker disabled")
		return
	}

	interval := workerInterval()
	go func() {
		timer := time.NewTimer(10 * time.Second)
		defer timer.Stop()

		select {
		case <-ctx.Done():
			return
		case <-timer.C:
		}

		s.runWorkerCycle(ctx)

		ticker := time.NewTicker(interval)
		defer ticker.Stop()

		for {
			select {
			case <-ctx.Done():
				return
			case <-ticker.C:
				s.runWorkerCycle(ctx)
			}
		}
	}()
}

func workerEnabled() bool {
	raw := strings.ToLower(strings.TrimSpace(
		os.Getenv("SECOPS_WORKER_ENABLED"),
	))
	switch raw {
	case "0", "false", "no", "off":
		return false
	default:
		return true
	}
}

func workerInterval() time.Duration {
	seconds := 60
	if raw := strings.TrimSpace(os.Getenv("SECOPS_INTERVAL_SECONDS")); raw != "" {
		if parsed, err := strconv.Atoi(raw); err == nil &&
			parsed >= 30 &&
			parsed <= 3600 {
			seconds = parsed
		}
	}
	return time.Duration(seconds) * time.Second
}

func (s *Service) runWorkerCycle(ctx context.Context) {
	lock, acquired, err := s.repository.AcquireWorkerLock(ctx)
	if err != nil {
		log.Printf("secops worker lock failed error=%v", err)
		return
	}
	if !acquired {
		return
	}
	defer s.repository.ReleaseWorkerLock(context.Background(), lock)

	applications, err := s.repository.ListActiveApplications(ctx)
	if err != nil {
		log.Printf("secops worker application list failed error=%v", err)
		return
	}

	for _, item := range applications {
		if ctx.Err() != nil {
			return
		}
		if _, err := s.RunDetections(
			ctx,
			item[0],
			item[1],
			"WORKER",
		); err != nil {
			log.Printf(
				"secops detection run failed tenant=%s application=%s error=%v",
				item[0],
				item[1],
				err,
			)
		}
	}
}

func (s *Service) ListRules(
	ctx context.Context,
	tenantID string,
	applicationID string,
) ([]DetectionRule, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return nil, err
	}
	if err := s.repository.EnsureDefaultRules(
		ctx,
		tenantID,
		applicationID,
	); err != nil {
		return nil, err
	}
	return s.repository.ListRules(ctx, tenantID, applicationID)
}

func (s *Service) UpdateRule(
	ctx context.Context,
	tenantID string,
	applicationID string,
	detectorKey string,
	input UpdateDetectionRuleInput,
) (DetectionRule, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return DetectionRule{}, err
	}
	detectorKey = strings.ToUpper(strings.TrimSpace(detectorKey))
	if !knownDetector(detectorKey) {
		return DetectionRule{}, fmt.Errorf("unknown detector_key")
	}
	if input.Severity != "" {
		severity, err := normalizeSeverity(input.Severity)
		if err != nil {
			return DetectionRule{}, err
		}
		input.Severity = severity
	}
	if input.WindowMinutes != nil {
		if *input.WindowMinutes < 1 || *input.WindowMinutes > 1440 {
			return DetectionRule{}, fmt.Errorf(
				"window_minutes must be between 1 and 1440",
			)
		}
	}
	if input.Threshold != nil {
		if *input.Threshold < 1 || *input.Threshold > 100000 {
			return DetectionRule{}, fmt.Errorf(
				"threshold must be between 1 and 100000",
			)
		}
	}
	if input.DistinctThreshold != nil {
		if *input.DistinctThreshold < 1 ||
			*input.DistinctThreshold > 100000 {
			return DetectionRule{}, fmt.Errorf(
				"distinct_threshold must be between 1 and 100000",
			)
		}
	}

	if err := s.repository.EnsureDefaultRules(
		ctx,
		tenantID,
		applicationID,
	); err != nil {
		return DetectionRule{}, err
	}

	return s.repository.UpdateRule(
		ctx,
		tenantID,
		applicationID,
		detectorKey,
		input,
	)
}

func knownDetector(value string) bool {
	switch value {
	case DetectorCredentialStuffing,
		DetectorMFAFatigue,
		DetectorRecoveryAbuse,
		DetectorDistributedIdentity,
		DetectorCriticalRiskCluster,
		DetectorImpossibleTravel:
		return true
	default:
		return false
	}
}

func (s *Service) RunDetections(
	ctx context.Context,
	tenantID string,
	applicationID string,
	source string,
) (RunResult, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return RunResult{}, err
	}
	source = strings.ToUpper(strings.TrimSpace(source))
	if source == "" {
		source = "MANUAL"
	}
	if len(source) > 40 {
		source = source[:40]
	}

	if err := s.repository.EnsureDefaultRules(
		ctx,
		tenantID,
		applicationID,
	); err != nil {
		return RunResult{}, err
	}

	rules, err := s.repository.ListRules(ctx, tenantID, applicationID)
	if err != nil {
		return RunResult{}, err
	}

	maxWindow := 15
	for _, rule := range rules {
		if rule.WindowMinutes > maxWindow {
			maxWindow = rule.WindowMinutes
		}
	}

	now := time.Now().UTC()
	run, err := s.repository.CreateRun(
		ctx,
		tenantID,
		applicationID,
		source,
		now.Add(-time.Duration(maxWindow)*time.Minute),
		now,
	)
	if err != nil {
		return RunResult{}, err
	}

	result := RunResult{
		RunID:          run.ID,
		DetectorCounts: map[string]int{},
		StartedAt:      run.StartedAt,
	}

	for _, rule := range rules {
		if !rule.Enabled {
			continue
		}

		candidates, queryErr := s.repository.QueryCandidates(ctx, rule, now)
		if queryErr != nil {
			_ = s.repository.CompleteRun(
				ctx,
				run.ID,
				"FAILED",
				result.FindingsCreated,
				result.FindingsUpdated,
				result.Campaigns,
				map[string]any{"detector_counts": result.DetectorCounts},
				queryErr.Error(),
			)
			return RunResult{}, queryErr
		}

		result.DetectorCounts[rule.DetectorKey] = len(candidates)

		for _, candidate := range candidates {
			candidate.Severity = strongestSeverity(
				rule.Severity,
				candidate.Severity,
			)
			if candidate.OccurrenceCount <= 0 {
				candidate.OccurrenceCount = 1
			}
			if candidate.FirstSeen.IsZero() {
				candidate.FirstSeen = now
			}
			if candidate.LastSeen.IsZero() {
				candidate.LastSeen = now
			}

			campaignActiveKey := digest(
				"campaign",
				applicationID,
				candidate.CampaignType,
				candidate.CampaignKey,
			)
			campaign, err := s.repository.UpsertCampaign(
				ctx,
				tenantID,
				applicationID,
				campaignActiveKey,
				candidate,
			)
			if err != nil {
				_ = s.repository.CompleteRun(
					ctx,
					run.ID,
					"FAILED",
					result.FindingsCreated,
					result.FindingsUpdated,
					result.Campaigns,
					map[string]any{"detector_counts": result.DetectorCounts},
					err.Error(),
				)
				return RunResult{}, err
			}
			result.Campaigns++

			findingActiveKey := digest(
				"finding",
				applicationID,
				candidate.DetectorKey,
				candidate.CorrelationKey,
			)
			finding, inserted, err := s.repository.UpsertFinding(
				ctx,
				tenantID,
				applicationID,
				findingActiveKey,
				campaign.ID,
				candidate,
			)
			if err != nil {
				_ = s.repository.CompleteRun(
					ctx,
					run.ID,
					"FAILED",
					result.FindingsCreated,
					result.FindingsUpdated,
					result.Campaigns,
					map[string]any{"detector_counts": result.DetectorCounts},
					err.Error(),
				)
				return RunResult{}, err
			}

			if inserted {
				result.FindingsCreated++
				s.recordFindingEvent(ctx, finding)
			} else {
				result.FindingsUpdated++
			}
		}
	}

	completedAt := time.Now().UTC()
	result.CompletedAt = completedAt

	stats := map[string]any{
		"detector_counts":  result.DetectorCounts,
		"findings_created": result.FindingsCreated,
		"findings_updated": result.FindingsUpdated,
		"campaign_updates": result.Campaigns,
	}
	if err := s.repository.CompleteRun(
		ctx,
		run.ID,
		"SUCCESS",
		result.FindingsCreated,
		result.FindingsUpdated,
		result.Campaigns,
		stats,
		"",
	); err != nil {
		return RunResult{}, err
	}

	return result, nil
}

func (s *Service) recordFindingEvent(
	ctx context.Context,
	finding Finding,
) {
	if s.events == nil {
		return
	}
	eventType := "SECOPS_" + finding.DetectorKey + "_DETECTED"
	metadata := map[string]any{
		"finding_id":       finding.ID,
		"detector_key":     finding.DetectorKey,
		"correlation_key":  finding.CorrelationKey,
		"campaign_id":      finding.CampaignID,
		"occurrence_count": finding.OccurrenceCount,
	}
	if finding.DeviceID != nil {
		metadata["device_id"] = *finding.DeviceID
	}
	if finding.SourceIP != "" {
		metadata["source_ip"] = finding.SourceIP
	}

	_ = s.events.Record(
		ctx,
		securityevent.RecordInput{
			TenantID:      finding.TenantID,
			ApplicationID: finding.ApplicationID,
			IdentityID:    finding.IdentityID,
			EventType:     eventType,
			Severity:      finding.Severity,
			Result:        "FAILURE",
			ActorType:     "SECOPS_DETECTOR",
			ActorID:       finding.DetectorKey,
			Source:        "SECOPS",
			IPAddress:     finding.SourceIP,
			CorrelationID: finding.ID,
			Metadata:      metadata,
		},
	)
}

func (s *Service) ListFindings(
	ctx context.Context,
	tenantID string,
	applicationID string,
	query FindingQuery,
) ([]Finding, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return nil, err
	}
	query.Status = strings.ToUpper(strings.TrimSpace(query.Status))
	query.Severity = strings.ToUpper(strings.TrimSpace(query.Severity))
	query.DetectorKey = strings.ToUpper(strings.TrimSpace(query.DetectorKey))
	if query.IdentityID != "" {
		if _, err := uuid.Parse(query.IdentityID); err != nil {
			return nil, fmt.Errorf("identity_id is invalid")
		}
	}
	return s.repository.ListFindings(
		ctx,
		tenantID,
		applicationID,
		query,
	)
}

func (s *Service) UpdateFindingStatus(
	ctx context.Context,
	tenantID string,
	applicationID string,
	findingID string,
	status string,
) (Finding, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return Finding{}, err
	}
	if _, err := uuid.Parse(findingID); err != nil {
		return Finding{}, fmt.Errorf("finding id is invalid")
	}
	status, err := normalizeFindingStatus(status)
	if err != nil {
		return Finding{}, err
	}
	return s.repository.UpdateFindingStatus(
		ctx,
		tenantID,
		applicationID,
		findingID,
		status,
	)
}

func (s *Service) ListCampaigns(
	ctx context.Context,
	tenantID string,
	applicationID string,
	status string,
	limit int,
) ([]Campaign, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return nil, err
	}
	status = strings.ToUpper(strings.TrimSpace(status))
	if status != "" {
		if _, err := normalizeCampaignStatus(status); err != nil {
			return nil, err
		}
	}
	return s.repository.ListCampaigns(
		ctx,
		tenantID,
		applicationID,
		status,
		limit,
	)
}

func (s *Service) UpdateCampaignStatus(
	ctx context.Context,
	tenantID string,
	applicationID string,
	campaignID string,
	status string,
) (Campaign, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return Campaign{}, err
	}
	if _, err := uuid.Parse(campaignID); err != nil {
		return Campaign{}, fmt.Errorf("campaign id is invalid")
	}
	status, err := normalizeCampaignStatus(status)
	if err != nil {
		return Campaign{}, err
	}
	return s.repository.UpdateCampaignStatus(
		ctx,
		tenantID,
		applicationID,
		campaignID,
		status,
	)
}

func (s *Service) CreateIndicator(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input CreateIndicatorInput,
	actorType string,
	actorID string,
) (Indicator, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return Indicator{}, err
	}

	indicatorType := strings.ToUpper(strings.TrimSpace(input.IndicatorType))
	action := strings.ToUpper(strings.TrimSpace(input.Action))
	if action == "" {
		action = IndicatorMonitor
	}
	if action != IndicatorMonitor && action != IndicatorBlock {
		return Indicator{}, fmt.Errorf("action must be MONITOR or BLOCK")
	}
	severity, err := normalizeSeverity(input.Severity)
	if err != nil {
		return Indicator{}, err
	}
	if strings.TrimSpace(input.Severity) == "" {
		severity = SeverityHigh
	}

	normalized, display, err := normalizeIndicator(
		indicatorType,
		input.Value,
	)
	if err != nil {
		return Indicator{}, err
	}

	if input.ExpiresAt != nil &&
		!input.ExpiresAt.After(time.Now().UTC()) {
		return Indicator{}, fmt.Errorf("expires_at must be in the future")
	}
	if len(input.Label) > 200 {
		return Indicator{}, fmt.Errorf("label must be 200 characters or fewer")
	}
	if len(input.Reason) > 2000 {
		return Indicator{}, fmt.Errorf("reason must be 2000 characters or fewer")
	}

	input.IndicatorType = indicatorType
	input.Value = display
	input.Action = action
	input.Severity = severity
	input.Label = strings.TrimSpace(input.Label)
	input.Reason = strings.TrimSpace(input.Reason)
	actorType = strings.TrimSpace(actorType)
	if actorType == "" {
		actorType = "SYSTEM"
	}

	activeKey := digest(
		"ioc",
		applicationID,
		indicatorType,
		normalized,
	)

	return s.repository.CreateIndicator(
		ctx,
		tenantID,
		applicationID,
		activeKey,
		normalized,
		input,
		actorType,
		strings.TrimSpace(actorID),
	)
}

func normalizeIndicator(
	indicatorType string,
	value string,
) (normalized string, display string, err error) {
	value = strings.TrimSpace(value)
	if value == "" {
		return "", "", fmt.Errorf("indicator value is required")
	}
	if len(value) > 500 {
		return "", "", fmt.Errorf("indicator value is too long")
	}

	switch indicatorType {
	case IndicatorIP:
		ip := net.ParseIP(value)
		if ip == nil {
			return "", "", fmt.Errorf("IP indicator is invalid")
		}
		canonical := ip.String()
		return canonical, canonical, nil

	case IndicatorCIDR:
		_, network, err := net.ParseCIDR(value)
		if err != nil {
			return "", "", fmt.Errorf("CIDR indicator is invalid")
		}
		canonical := network.String()
		return canonical, canonical, nil

	case IndicatorIdentityID, IndicatorDeviceID:
		parsed, err := uuid.Parse(value)
		if err != nil {
			return "", "", fmt.Errorf("%s indicator must be a UUID", indicatorType)
		}
		canonical := parsed.String()
		return canonical, canonical, nil

	case IndicatorEmail:
		emailValue := strings.ToLower(value)
		parsed, err := mail.ParseAddress(emailValue)
		if err != nil || !strings.EqualFold(parsed.Address, emailValue) {
			return "", "", fmt.Errorf("EMAIL indicator is invalid")
		}
		return emailValue, emailValue, nil

	case IndicatorExternalUserID:
		if len(value) > 255 {
			return "", "", fmt.Errorf(
				"EXTERNAL_USER_ID indicator must be 255 characters or fewer",
			)
		}
		return value, value, nil

	default:
		return "", "", fmt.Errorf(
			"indicator_type must be IP, CIDR, IDENTITY_ID, DEVICE_ID, EMAIL, or EXTERNAL_USER_ID",
		)
	}
}

func (s *Service) ListIndicators(
	ctx context.Context,
	tenantID string,
	applicationID string,
	status string,
	limit int,
) ([]Indicator, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return nil, err
	}
	status = strings.ToUpper(strings.TrimSpace(status))
	if status != "" &&
		status != IndicatorActive &&
		status != IndicatorRevoked {
		return nil, fmt.Errorf("status must be ACTIVE or REVOKED")
	}
	return s.repository.ListIndicators(
		ctx,
		tenantID,
		applicationID,
		status,
		limit,
	)
}

func (s *Service) RevokeIndicator(
	ctx context.Context,
	tenantID string,
	applicationID string,
	indicatorID string,
) (Indicator, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return Indicator{}, err
	}
	if _, err := uuid.Parse(indicatorID); err != nil {
		return Indicator{}, fmt.Errorf("indicator id is invalid")
	}
	return s.repository.RevokeIndicator(
		ctx,
		tenantID,
		applicationID,
		indicatorID,
	)
}

func (s *Service) MatchBlockingIndicator(
	ctx context.Context,
	input BlockCheckInput,
) (*Indicator, error) {
	if err := validateScopeIDs(
		input.TenantID,
		input.ApplicationID,
	); err != nil {
		return nil, err
	}
	input.IdentityID = strings.TrimSpace(input.IdentityID)
	input.DeviceID = strings.TrimSpace(input.DeviceID)
	input.Email = strings.ToLower(strings.TrimSpace(input.Email))
	input.ExternalUserID = strings.TrimSpace(input.ExternalUserID)

	if input.IPAddress != "" {
		ip := net.ParseIP(strings.TrimSpace(input.IPAddress))
		if ip != nil {
			input.IPAddress = ip.String()
		} else {
			input.IPAddress = ""
		}
	}

	return s.repository.MatchBlockingIndicator(ctx, input)
}

func (s *Service) CreateCase(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input CreateCaseInput,
	actorType string,
	actorID string,
) (Case, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return Case{}, err
	}
	input.Title = strings.TrimSpace(input.Title)
	if input.Title == "" {
		return Case{}, fmt.Errorf("title is required")
	}
	if len(input.Title) > 220 {
		return Case{}, fmt.Errorf("title must be 220 characters or fewer")
	}
	input.Description = strings.TrimSpace(input.Description)
	if len(input.Description) > 10000 {
		return Case{}, fmt.Errorf("description is too long")
	}
	severity, err := normalizeSeverity(input.Severity)
	if err != nil {
		return Case{}, err
	}
	if input.Severity == "" {
		severity = SeverityHigh
	}
	input.Severity = severity
	input.Assignee = strings.TrimSpace(input.Assignee)
	if len(input.Assignee) > 320 {
		return Case{}, fmt.Errorf("assignee is too long")
	}
	return s.repository.CreateCase(
		ctx,
		tenantID,
		applicationID,
		input,
		actorType,
		actorID,
	)
}

func (s *Service) ListCases(
	ctx context.Context,
	tenantID string,
	applicationID string,
	status string,
	limit int,
) ([]Case, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return nil, err
	}
	status = strings.ToUpper(strings.TrimSpace(status))
	if status != "" {
		if _, err := normalizeCaseStatus(status); err != nil {
			return nil, err
		}
	}
	return s.repository.ListCases(
		ctx,
		tenantID,
		applicationID,
		status,
		limit,
	)
}

func (s *Service) GetCase(
	ctx context.Context,
	tenantID string,
	applicationID string,
	caseID string,
) (CaseDetail, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return CaseDetail{}, err
	}
	if _, err := uuid.Parse(caseID); err != nil {
		return CaseDetail{}, fmt.Errorf("case id is invalid")
	}
	return s.repository.GetCase(
		ctx,
		tenantID,
		applicationID,
		caseID,
	)
}

func (s *Service) UpdateCase(
	ctx context.Context,
	tenantID string,
	applicationID string,
	caseID string,
	input UpdateCaseInput,
) (Case, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return Case{}, err
	}
	if _, err := uuid.Parse(caseID); err != nil {
		return Case{}, fmt.Errorf("case id is invalid")
	}
	input.Title = strings.TrimSpace(input.Title)
	input.Description = strings.TrimSpace(input.Description)
	input.Assignee = strings.TrimSpace(input.Assignee)

	if input.Title != "" && len(input.Title) > 220 {
		return Case{}, fmt.Errorf("title is too long")
	}
	if len(input.Description) > 10000 {
		return Case{}, fmt.Errorf("description is too long")
	}
	if input.Severity != "" {
		value, err := normalizeSeverity(input.Severity)
		if err != nil {
			return Case{}, err
		}
		input.Severity = value
	}
	if input.Status != "" {
		value, err := normalizeCaseStatus(input.Status)
		if err != nil {
			return Case{}, err
		}
		input.Status = value
	}
	return s.repository.UpdateCase(
		ctx,
		tenantID,
		applicationID,
		caseID,
		input,
	)
}

func (s *Service) AttachFinding(
	ctx context.Context,
	tenantID string,
	applicationID string,
	caseID string,
	findingID string,
	actorType string,
	actorID string,
) error {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return err
	}
	if _, err := uuid.Parse(caseID); err != nil {
		return fmt.Errorf("case id is invalid")
	}
	if _, err := uuid.Parse(findingID); err != nil {
		return fmt.Errorf("finding id is invalid")
	}
	return s.repository.AttachFinding(
		ctx,
		tenantID,
		applicationID,
		caseID,
		findingID,
		actorType,
		actorID,
	)
}

func (s *Service) AddCaseNote(
	ctx context.Context,
	tenantID string,
	applicationID string,
	caseID string,
	note string,
	actorType string,
	actorID string,
) (CaseNote, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return CaseNote{}, err
	}
	if _, err := uuid.Parse(caseID); err != nil {
		return CaseNote{}, fmt.Errorf("case id is invalid")
	}
	note = strings.TrimSpace(note)
	if note == "" {
		return CaseNote{}, fmt.Errorf("note is required")
	}
	if len(note) > 10000 {
		return CaseNote{}, fmt.Errorf("note is too long")
	}
	return s.repository.AddCaseNote(
		ctx,
		tenantID,
		applicationID,
		caseID,
		note,
		actorType,
		actorID,
	)
}

func (s *Service) Dashboard(
	ctx context.Context,
	tenantID string,
	applicationID string,
	windowHours int,
) (Dashboard, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return Dashboard{}, err
	}
	return s.repository.Dashboard(
		ctx,
		tenantID,
		applicationID,
		windowHours,
	)
}

func (s *Service) Timeline(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
	deviceID string,
	limit int,
) ([]TimelineEvent, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return nil, err
	}
	identityID = strings.TrimSpace(identityID)
	deviceID = strings.TrimSpace(deviceID)
	if identityID == "" && deviceID == "" {
		return nil, fmt.Errorf(
			"identity_id or device_id is required",
		)
	}
	if identityID != "" {
		if _, err := uuid.Parse(identityID); err != nil {
			return nil, fmt.Errorf("identity_id is invalid")
		}
	}
	if deviceID != "" {
		if _, err := uuid.Parse(deviceID); err != nil {
			return nil, fmt.Errorf("device_id is invalid")
		}
	}
	return s.repository.Timeline(
		ctx,
		tenantID,
		applicationID,
		identityID,
		deviceID,
		limit,
	)
}

type exportCursor struct {
	Time   time.Time `json:"time"`
	Source string    `json:"source"`
	ID     string    `json:"id"`
}

func (s *Service) Export(
	ctx context.Context,
	tenantID string,
	applicationID string,
	query ExportQuery,
) (ExportPage, error) {
	if err := validateScopeIDs(tenantID, applicationID); err != nil {
		return ExportPage{}, err
	}

	since := time.Now().UTC().Add(-24 * time.Hour)
	if query.Since != nil {
		since = query.Since.UTC()
	}
	if since.Before(time.Now().UTC().Add(-3650 * 24 * time.Hour)) {
		return ExportPage{}, fmt.Errorf("since is outside supported range")
	}

	var cursor exportCursor
	var err error
	if strings.TrimSpace(query.Cursor) != "" {
		cursor, err = decodeExportCursor(query.Cursor)
		if err != nil {
			return ExportPage{}, err
		}
	}

	items, err := s.repository.Export(
		ctx,
		tenantID,
		applicationID,
		cursor,
		since,
		query.Limit,
	)
	if err != nil {
		return ExportPage{}, err
	}

	page := ExportPage{Items: items}
	if len(items) > 0 {
		last := items[len(items)-1]
		page.NextCursor, err = encodeExportCursor(exportCursor{
			Time:   last.OccurredAt,
			Source: last.Source,
			ID:     last.ID,
		})
		if err != nil {
			return ExportPage{}, err
		}
	}
	return page, nil
}

func encodeExportCursor(value exportCursor) (string, error) {
	payload, err := json.Marshal(value)
	if err != nil {
		return "", fmt.Errorf("encode export cursor: %w", err)
	}
	return base64.RawURLEncoding.EncodeToString(payload), nil
}

func decodeExportCursor(value string) (exportCursor, error) {
	raw, err := base64.RawURLEncoding.DecodeString(
		strings.TrimSpace(value),
	)
	if err != nil {
		return exportCursor{}, fmt.Errorf("cursor is invalid")
	}
	var result exportCursor
	if err := json.Unmarshal(raw, &result); err != nil {
		return exportCursor{}, fmt.Errorf("cursor is invalid")
	}
	if result.Time.IsZero() || result.Source == "" || result.ID == "" {
		return exportCursor{}, fmt.Errorf("cursor is invalid")
	}
	return result, nil
}

func validateScopeIDs(tenantID, applicationID string) error {
	if _, err := uuid.Parse(strings.TrimSpace(tenantID)); err != nil {
		return fmt.Errorf("tenant id is invalid")
	}
	if _, err := uuid.Parse(strings.TrimSpace(applicationID)); err != nil {
		return fmt.Errorf("application id is invalid")
	}
	return nil
}

func normalizeSeverity(value string) (string, error) {
	value = strings.ToUpper(strings.TrimSpace(value))
	if value == "" {
		return SeverityHigh, nil
	}
	switch value {
	case SeverityInfo,
		SeverityWarning,
		SeverityHigh,
		SeverityCritical:
		return value, nil
	default:
		return "", fmt.Errorf(
			"severity must be INFO, WARNING, HIGH, or CRITICAL",
		)
	}
}

func strongestSeverity(values ...string) string {
	best := SeverityInfo
	bestRank := 1
	for _, value := range values {
		normalized, err := normalizeSeverity(value)
		if err != nil {
			continue
		}
		rank := severityRank(normalized)
		if rank > bestRank {
			best = normalized
			bestRank = rank
		}
	}
	return best
}

func severityRank(value string) int {
	switch strings.ToUpper(value) {
	case SeverityCritical:
		return 4
	case SeverityHigh:
		return 3
	case SeverityWarning:
		return 2
	default:
		return 1
	}
}

func normalizeFindingStatus(value string) (string, error) {
	value = strings.ToUpper(strings.TrimSpace(value))
	switch value {
	case FindingOpen,
		FindingAcknowledged,
		FindingInvestigating,
		FindingResolved,
		FindingFalsePositive:
		return value, nil
	default:
		return "", fmt.Errorf(
			"finding status must be OPEN, ACKNOWLEDGED, INVESTIGATING, RESOLVED, or FALSE_POSITIVE",
		)
	}
}

func normalizeCampaignStatus(value string) (string, error) {
	value = strings.ToUpper(strings.TrimSpace(value))
	switch value {
	case CampaignOpen,
		CampaignMonitoring,
		CampaignResolved,
		CampaignFalsePositive:
		return value, nil
	default:
		return "", fmt.Errorf(
			"campaign status must be OPEN, MONITORING, RESOLVED, or FALSE_POSITIVE",
		)
	}
}

func normalizeCaseStatus(value string) (string, error) {
	value = strings.ToUpper(strings.TrimSpace(value))
	switch value {
	case CaseOpen,
		CaseInvestigating,
		CaseContained,
		CaseResolved,
		CaseClosed:
		return value, nil
	default:
		return "", fmt.Errorf(
			"case status must be OPEN, INVESTIGATING, CONTAINED, RESOLVED, or CLOSED",
		)
	}
}

func digest(parts ...string) string {
	h := sha256.New()
	for _, part := range parts {
		_, _ = h.Write([]byte(part))
		_, _ = h.Write([]byte{0})
	}
	return hex.EncodeToString(h.Sum(nil))
}

var _ = errors.Is
