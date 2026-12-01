package risk

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"math"
	"sort"
	"strings"
	"time"

	"github.com/redis/go-redis/v9"

	"github.com/pracsphere/prac2fa/internal/challenge"
)

var velocityScript = redis.NewScript(`
local current = redis.call("INCR", KEYS[1])
if current == 1 then
redis.call("PEXPIRE", KEYS[1], ARGV[1])
end
return current
`)

type Service struct {
	repo  *Repository
	redis *redis.Client
}

func NewService(repo *Repository, redisClient *redis.Client) *Service {
	return &Service{
		repo:  repo,
		redis: redisClient,
	}
}

func (s *Service) GetEffectivePolicy(
	ctx context.Context,
	tenantID string,
	applicationID string,
) (Policy, error) {
	item, err := s.repo.GetPolicy(ctx, tenantID, applicationID)
	if err == nil {
		return item, nil
	}
	if err != ErrNotFound {
		return Policy{}, err
	}
	return DefaultPolicy(tenantID, applicationID), nil
}

func (s *Service) UpdatePolicy(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input UpdatePolicyInput,
) (Policy, error) {
	normalized, err := NormalizePolicyUpdate(input)
	if err != nil {
		return Policy{}, err
	}
	return s.repo.UpsertPolicy(
		ctx,
		tenantID,
		applicationID,
		normalized,
	)
}

func (s *Service) Assess(
	ctx context.Context,
	input AssessmentInput,
) (Assessment, error) {
	policy, err := s.GetEffectivePolicy(
		ctx,
		input.TenantID,
		input.ApplicationID,
	)
	if err != nil {
		return Assessment{}, err
	}

	geo, err := NormalizeGeo(input.Geo)
	if err != nil {
		return Assessment{}, err
	}
	input.Geo = geo

	if input.Metadata == nil {
		input.Metadata = map[string]any{}
	}

	assessment := Assessment{
		TenantID:        input.TenantID,
		ApplicationID:   input.ApplicationID,
		IdentityID:      input.IdentityID,
		RequestedMethod: string(input.Method),
		Purpose:         string(input.Purpose),
		IPAddress:       strings.TrimSpace(input.IPAddress),
		UserAgent:       strings.TrimSpace(input.UserAgent),
		DeviceID:        strings.TrimSpace(input.DeviceID),
		SessionHash:     hashSession(input.SessionID),
		CountryCode:     input.Geo.CountryCode,
		Latitude:        input.Geo.Latitude,
		Longitude:       input.Geo.Longitude,
		GeoSource:       input.Geo.Source,
		RequiredMethods: append([]string(nil), policy.StrongMethods...),
		Signals:         []Signal{},
		Metadata:        input.Metadata,
	}

	if !policy.Enabled {
		assessment.Score = 0
		assessment.Level = LevelLow
		assessment.Decision = DecisionAllow
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"RISK_ENGINE_DISABLED",
				0,
				"INFO",
				nil,
			),
		)
		return s.repo.CreateAssessment(ctx, assessment)
	}

	if blocked, err := s.cooldownActive(
		ctx,
		input.ApplicationID,
		input.IdentityID,
		input.IPAddress,
	); err != nil {
		return Assessment{}, err
	} else if blocked {
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"IDENTITY_SOURCE_COOLDOWN",
				100,
				"CRITICAL",
				map[string]any{
					"scope": "identity+source_ip",
				},
			),
		)
	}

	networkRule, err := s.repo.MatchNetworkRule(
		ctx,
		input.TenantID,
		input.ApplicationID,
		input.IPAddress,
	)
	if err != nil {
		return Assessment{}, err
	}

	if networkRule != nil {
		switch networkRule.Action {
		case "BLOCK":
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"NETWORK_BLOCKLIST",
					100,
					"CRITICAL",
					map[string]any{
						"cidr":  networkRule.CIDR,
						"label": networkRule.Label,
					},
				),
			)
		case "WATCH":
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"NETWORK_WATCHLIST",
					policy.WatchNetworkScore,
					"HIGH",
					map[string]any{
						"cidr":  networkRule.CIDR,
						"label": networkRule.Label,
					},
				),
			)
		case "TRUST":
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"TRUSTED_NETWORK",
					-policy.TrustedNetworkDiscount,
					"INFO",
					map[string]any{
						"cidr":  networkRule.CIDR,
						"label": networkRule.Label,
					},
				),
			)
		}
	}

	stats, err := s.repo.FailureStats(
		ctx,
		input.TenantID,
		input.ApplicationID,
		input.IdentityID,
		input.IPAddress,
	)
	if err != nil {
		return Assessment{}, err
	}

	if stats.IdentityFailures15m >= policy.MaxIdentityFailures15m {
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"IDENTITY_FAILURE_VELOCITY",
				policy.IdentityFailureScore,
				"HIGH",
				map[string]any{
					"failures_15m": stats.IdentityFailures15m,
					"threshold":    policy.MaxIdentityFailures15m,
					"protection":   "source-scoped; identity is not globally locked",
				},
			),
		)
	}

	if stats.IPFailures15m >= policy.MaxIPFailures15m {
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"SOURCE_FAILURE_VELOCITY",
				policy.IPFailureScore,
				"HIGH",
				map[string]any{
					"failures_15m": stats.IPFailures15m,
					"threshold":    policy.MaxIPFailures15m,
				},
			),
		)
	}

	if stats.DistinctIdentitiesFromIP15m >=
		policy.CredentialStuffingDistinctIdentities {
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"CREDENTIAL_STUFFING_PATTERN",
				policy.CredentialStuffingScore,
				"CRITICAL",
				map[string]any{
					"distinct_identities_15m": stats.DistinctIdentitiesFromIP15m,
					"threshold":               policy.CredentialStuffingDistinctIdentities,
				},
			),
		)
	}

	if stats.PushPrompts10m >= policy.MaxPushPrompts10m ||
		stats.PushDenials10m >= policy.MaxPushDenials10m {
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"MFA_FATIGUE_PATTERN",
				policy.MFAFatigueScore,
				"HIGH",
				map[string]any{
					"push_prompts_10m": stats.PushPrompts10m,
					"push_denials_10m": stats.PushDenials10m,
				},
			),
		)

		assessment.RequiredMethods = []string{
			string(challenge.MethodPasskey),
		}
	}

	identityVelocity, err := s.bumpVelocity(
		ctx,
		"identity",
		[]string{input.ApplicationID, input.IdentityID},
		10*time.Minute,
	)
	if err != nil {
		return Assessment{}, err
	}

	if identityVelocity > policy.MaxIdentityChallenges10m {
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"IDENTITY_CHALLENGE_VELOCITY",
				policy.VelocityScore,
				"HIGH",
				map[string]any{
					"count_10m": identityVelocity,
					"threshold": policy.MaxIdentityChallenges10m,
				},
			),
		)
	}

	ipVelocity, err := s.bumpVelocity(
		ctx,
		"ip",
		[]string{input.ApplicationID, input.IPAddress},
		time.Minute,
	)
	if err != nil {
		return Assessment{}, err
	}

	if ipVelocity > policy.MaxIPChallenges1m {
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"SOURCE_CHALLENGE_VELOCITY",
				policy.VelocityScore,
				"HIGH",
				map[string]any{
					"count_1m":  ipVelocity,
					"threshold": policy.MaxIPChallenges1m,
				},
			),
		)
	}

	if input.DeviceID != "" {
		deviceStatus, err := s.repo.DeviceStatus(
			ctx,
			input.IdentityID,
			input.DeviceID,
		)
		if err != nil {
			return Assessment{}, err
		}

		switch {
		case !deviceStatus.Exists:
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"DEVICE_IDENTITY_MISMATCH",
					50,
					"HIGH",
					nil,
				),
			)
		case deviceStatus.Revoked:
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"REVOKED_DEVICE",
					100,
					"CRITICAL",
					nil,
				),
			)
		case deviceStatus.Trusted:
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"TRUSTED_DEVICE",
					-policy.TrustedDeviceDiscount,
					"INFO",
					nil,
				),
			)
		default:
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"UNTRUSTED_DEVICE",
					policy.UntrustedDeviceScore,
					"WARNING",
					nil,
				),
			)
		}
	}

	previous, err := s.repo.LastApprovedAssessment(
		ctx,
		input.TenantID,
		input.ApplicationID,
		input.IdentityID,
	)
	if err != nil {
		return Assessment{}, err
	}

	if previous != nil {
		if previous.IPAddress != "" &&
			assessment.IPAddress != "" &&
			previous.IPAddress != assessment.IPAddress {
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"NEW_SOURCE_IP",
					policy.NewIPScore,
					"WARNING",
					map[string]any{
						"previous_ip": previous.IPAddress,
					},
				),
			)
		}

		if previous.UserAgent != "" &&
			assessment.UserAgent != "" &&
			previous.UserAgent != assessment.UserAgent {
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"USER_AGENT_CHANGE",
					policy.NewUserAgentScore,
					"WARNING",
					nil,
				),
			)
		}

		if previous.CountryCode != "" &&
			assessment.CountryCode != "" &&
			previous.CountryCode != assessment.CountryCode {
			assessment.Signals = append(
				assessment.Signals,
				signal(
					"COUNTRY_CHANGE",
					15,
					"WARNING",
					map[string]any{
						"previous_country": previous.CountryCode,
						"current_country":  assessment.CountryCode,
					},
				),
			)
		}

		if previous.Latitude != nil &&
			previous.Longitude != nil &&
			assessment.Latitude != nil &&
			assessment.Longitude != nil {
			distanceKM := haversineKM(
				*previous.Latitude,
				*previous.Longitude,
				*assessment.Latitude,
				*assessment.Longitude,
			)

			elapsed := time.Since(previous.CreatedAt)
			if elapsed < time.Second {
				elapsed = time.Second
			}

			speedKPH := distanceKM / elapsed.Hours()

			if distanceKM >= policy.ImpossibleTravelMinKM &&
				speedKPH >= policy.ImpossibleTravelKPH {
				assessment.Signals = append(
					assessment.Signals,
					signal(
						"IMPOSSIBLE_TRAVEL",
						policy.ImpossibleTravelScore,
						"CRITICAL",
						map[string]any{
							"distance_km":   round2(distanceKM),
							"speed_kph":     round2(speedKPH),
							"threshold_kph": policy.ImpossibleTravelKPH,
						},
					),
				)
			}
		}
	}

	switch input.Method {
	case challenge.MethodRecovery:
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"RECOVERY_FACTOR_REQUESTED",
				policy.RecoveryMethodScore,
				"WARNING",
				nil,
			),
		)
	}

	switch input.Purpose {
	case challenge.PurposePayment, challenge.PurposeAdminAction:
		assessment.Signals = append(
			assessment.Signals,
			signal(
				"SENSITIVE_AUTHENTICATION_PURPOSE",
				policy.SensitivePurposeScore,
				"WARNING",
				map[string]any{
					"purpose": input.Purpose,
				},
			),
		)
	}

	sort.SliceStable(
		assessment.Signals,
		func(i, j int) bool {
			return assessment.Signals[i].Score >
				assessment.Signals[j].Score
		},
	)

	assessment.Score = calculateScore(assessment.Signals)
	assessment.Level = riskLevel(assessment.Score)

	hardBlock := hasHardBlockSignal(assessment.Signals)

	switch {
	case hardBlock || assessment.Score >= policy.BlockThreshold:
		assessment.Decision = DecisionBlock
	case assessment.Score >= policy.StepUpThreshold:
		assessment.Decision = DecisionStepUp
	default:
		assessment.Decision = DecisionAllow
	}

	if assessment.Decision == DecisionBlock &&
		!hasSignal(assessment.Signals, "NETWORK_BLOCKLIST") &&
		!hasSignal(assessment.Signals, "REVOKED_DEVICE") {
		if err := s.setCooldown(
			ctx,
			input.ApplicationID,
			input.IdentityID,
			input.IPAddress,
			time.Duration(policy.CooldownMinutes)*time.Minute,
		); err != nil {
			return Assessment{}, err
		}
	}

	return s.repo.CreateAssessment(ctx, assessment)
}

func (s *Service) BindChallenge(
	ctx context.Context,
	assessment Assessment,
	challengeID string,
) error {
	return s.repo.BindChallenge(
		ctx,
		assessment.ID,
		assessment.TenantID,
		assessment.ApplicationID,
		challengeID,
	)
}

func (s *Service) ListAssessments(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
	decision string,
	limit int,
	offset int,
) ([]Assessment, error) {
	return s.repo.ListAssessments(
		ctx,
		tenantID,
		applicationID,
		identityID,
		decision,
		limit,
		offset,
	)
}

func (s *Service) Summary(
	ctx context.Context,
	tenantID string,
	applicationID string,
) (Summary, error) {
	return s.repo.Summary(ctx, tenantID, applicationID)
}

func (s *Service) ListNetworkRules(
	ctx context.Context,
	tenantID string,
	applicationID string,
) ([]NetworkRule, error) {
	return s.repo.ListNetworkRules(ctx, tenantID, applicationID)
}

func (s *Service) CreateNetworkRule(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input NetworkRuleInput,
) (NetworkRule, error) {
	normalized, err := NormalizeNetworkRuleInput(input)
	if err != nil {
		return NetworkRule{}, err
	}
	return s.repo.CreateNetworkRule(
		ctx,
		tenantID,
		applicationID,
		normalized,
	)
}

func (s *Service) DeleteNetworkRule(
	ctx context.Context,
	tenantID string,
	applicationID string,
	id string,
) error {
	return s.repo.DeleteNetworkRule(
		ctx,
		tenantID,
		applicationID,
		id,
	)
}

func (s *Service) bumpVelocity(
	ctx context.Context,
	namespace string,
	parts []string,
	window time.Duration,
) (int, error) {
	if s.redis == nil {
		return 0, fmt.Errorf("risk velocity Redis client is unavailable")
	}

	keyParts := []string{"prac2fa", "risk", "velocity", sanitizeKey(namespace)}
	for _, part := range parts {
		keyParts = append(keyParts, sanitizeKey(part))
	}

	now := time.Now().UTC()
	windowMillis := window.Milliseconds()
	windowNumber := now.UnixMilli() / windowMillis
	keyParts = append(keyParts, fmt.Sprintf("%d", windowNumber))
	key := strings.Join(keyParts, ":")

	ttlMillis := ((windowNumber + 1) * windowMillis) - now.UnixMilli()
	if ttlMillis < 1 {
		ttlMillis = 1
	}

	result, err := velocityScript.Run(
		ctx,
		s.redis,
		[]string{key},
		ttlMillis,
	).Int64()
	if err != nil {
		return 0, fmt.Errorf("risk velocity counter: %w", err)
	}

	if result > int64(^uint(0)>>1) {
		return int(^uint(0) >> 1), nil
	}

	return int(result), nil
}

func (s *Service) cooldownActive(
	ctx context.Context,
	applicationID string,
	identityID string,
	ipAddress string,
) (bool, error) {
	if s.redis == nil {
		return false, fmt.Errorf("risk cooldown Redis client is unavailable")
	}

	key := cooldownKey(applicationID, identityID, ipAddress)
	value, err := s.redis.Exists(ctx, key).Result()
	if err != nil {
		return false, fmt.Errorf("check risk cooldown: %w", err)
	}
	return value > 0, nil
}

func (s *Service) setCooldown(
	ctx context.Context,
	applicationID string,
	identityID string,
	ipAddress string,
	ttl time.Duration,
) error {
	if s.redis == nil {
		return fmt.Errorf("risk cooldown Redis client is unavailable")
	}

	if ttl <= 0 {
		return nil
	}

	if err := s.redis.Set(
		ctx,
		cooldownKey(applicationID, identityID, ipAddress),
		"1",
		ttl,
	).Err(); err != nil {
		return fmt.Errorf("set risk cooldown: %w", err)
	}

	return nil
}

func cooldownKey(applicationID, identityID, ipAddress string) string {
	return strings.Join(
		[]string{
			"prac2fa",
			"risk",
			"cooldown",
			sanitizeKey(applicationID),
			sanitizeKey(identityID),
			sanitizeKey(ipAddress),
		},
		":",
	)
}

func sanitizeKey(value string) string {
	value = strings.TrimSpace(value)
	value = strings.ReplaceAll(value, ":", "_")
	if value == "" {
		return "_"
	}
	return value
}

func hashSession(value string) string {
	value = strings.TrimSpace(value)
	if value == "" {
		return ""
	}

	sum := sha256.Sum256([]byte(value))
	return hex.EncodeToString(sum[:])
}

func signal(
	code string,
	score int,
	severity string,
	details map[string]any,
) Signal {
	if details == nil {
		details = map[string]any{}
	}

	return Signal{
		Code:     code,
		Score:    score,
		Severity: severity,
		Details:  details,
	}
}

func calculateScore(signals []Signal) int {
	score := 0
	for _, item := range signals {
		score += item.Score
	}

	if score < 0 {
		return 0
	}
	if score > 100 {
		return 100
	}
	return score
}

func riskLevel(score int) string {
	switch {
	case score >= 75:
		return LevelCritical
	case score >= 40:
		return LevelHigh
	case score >= 20:
		return LevelElevated
	default:
		return LevelLow
	}
}

func hasHardBlockSignal(signals []Signal) bool {
	for _, item := range signals {
		switch item.Code {
		case "NETWORK_BLOCKLIST",
			"REVOKED_DEVICE",
			"IDENTITY_SOURCE_COOLDOWN":
			return true
		}
	}
	return false
}

func hasSignal(signals []Signal, code string) bool {
	for _, item := range signals {
		if item.Code == code {
			return true
		}
	}
	return false
}

func haversineKM(lat1, lon1, lat2, lon2 float64) float64 {
	const earthRadiusKM = 6371.0088

	toRadians := func(value float64) float64 {
		return value * math.Pi / 180
	}

	lat1Rad := toRadians(lat1)
	lat2Rad := toRadians(lat2)
	dLat := toRadians(lat2 - lat1)
	dLon := toRadians(lon2 - lon1)

	a := math.Sin(dLat/2)*math.Sin(dLat/2) +
		math.Cos(lat1Rad)*math.Cos(lat2Rad)*
			math.Sin(dLon/2)*math.Sin(dLon/2)

	return 2 * earthRadiusKM * math.Asin(math.Sqrt(a))
}

func round2(value float64) float64 {
	return math.Round(value*100) / 100
}
