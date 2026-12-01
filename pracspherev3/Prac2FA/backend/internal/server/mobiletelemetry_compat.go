package server

import (
	"log"
	"net/http"

	"github.com/pracsphere/prac2fa/internal/audit"
	"github.com/pracsphere/prac2fa/internal/mobileauth"
	"github.com/pracsphere/prac2fa/internal/securityevent"
)

// Generated batches emit paired recordMobileAudit/recordMobileSecurityEvent
// calls even though recordMobileTelemetry (batch 13) records both stores in
// one call. These wrappers each record exactly one half so the generated
// pairs net out to one audit row plus one security event, and regenerated
// server.go drafts compile without hand edits. Keep this file out of
// generated-batch rewrites.

func (s *Server) recordMobileAudit(
	r *http.Request,
	principal mobileauth.Principal,
	eventType string,
	metadata map[string]any,
) {
	tenantID := principal.TenantID
	applicationID := principal.ApplicationID
	identityID := principal.IdentityID

	var challengeID *string
	if value, ok := metadata["challenge_id"].(string); ok &&
		validUUID(value) {
		challengeID = &value
	}

	if err := s.audit.Record(
		r.Context(),
		audit.RecordInput{
			TenantID:      &tenantID,
			ApplicationID: &applicationID,
			IdentityID:    &identityID,
			ChallengeID:   challengeID,
			EventType:     eventType,
			Result:        telemetryResultForEvent(eventType),
			Severity:      audit.ClassifySeverity(eventType),
			ActorType:     "DEVICE",
			ActorID:       principal.DeviceID,
			Source:        "MOBILE",
			RequestID:     requestIDFromContext(r.Context()),
			IPAddress:     clientIP(r),
			UserAgent:     r.UserAgent(),
			Metadata:      metadata,
		},
	); err != nil {
		log.Printf(
			"mobile audit event failed request_id=%s event=%s error=%v",
			requestIDFromContext(r.Context()),
			eventType,
			err,
		)
	}
}

func (s *Server) recordMobileSecurityEvent(
	r *http.Request,
	principal mobileauth.Principal,
	identityID *string,
	eventType string,
	severity string,
	metadata map[string]any,
) {
	resolvedIdentityID := principal.IdentityID
	if identityID != nil && *identityID != "" {
		resolvedIdentityID = *identityID
	}

	var challengeID *string
	if value, ok := metadata["challenge_id"].(string); ok &&
		validUUID(value) {
		challengeID = &value
	}

	if err := s.securityEvent.Record(
		r.Context(),
		securityevent.RecordInput{
			TenantID:      principal.TenantID,
			ApplicationID: principal.ApplicationID,
			IdentityID:    &resolvedIdentityID,
			ChallengeID:   challengeID,
			EventType:     eventType,
			Severity:      severity,
			Result:        telemetryResultForEvent(eventType),
			ActorType:     "DEVICE",
			ActorID:       principal.DeviceID,
			Source:        "MOBILE",
			IPAddress:     clientIP(r),
			UserAgent:     r.UserAgent(),
			RequestID:     requestIDFromContext(r.Context()),
			CorrelationID: requestIDFromContext(r.Context()),
			Metadata:      metadata,
		},
	); err != nil {
		log.Printf(
			"mobile security event failed request_id=%s event=%s error=%v",
			requestIDFromContext(r.Context()),
			eventType,
			err,
		)
	}
}
