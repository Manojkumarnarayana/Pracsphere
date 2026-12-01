package server

import (
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"log"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/go-chi/chi/v5"

	"github.com/pracsphere/prac2fa/internal/challenge"
	"github.com/pracsphere/prac2fa/internal/config"
	emailfactor "github.com/pracsphere/prac2fa/internal/factors/email"
	"github.com/pracsphere/prac2fa/internal/hostedauth"
	"github.com/pracsphere/prac2fa/internal/identity"
	"github.com/pracsphere/prac2fa/internal/mailer"
)

// emailOTPKey resolves the HMAC key for e-mail codes.
//
//  1. EMAIL_OTP_HMAC_KEY (at least 32 characters), preferred.
//  2. Derived from TOTP_ENCRYPTION_KEY so existing stacks work unchanged.
//  3. A random per-process key outside production (codes then do not survive a restart).
func emailOTPKey(cfg config.Config) ([]byte, error) {
	if cfg.EmailOTPKey != "" {
		if len(cfg.EmailOTPKey) < 32 {
			return nil, errors.New("EMAIL_OTP_HMAC_KEY must be at least 32 characters")
		}
		return []byte(cfg.EmailOTPKey), nil
	}
	if cfg.TOTPEncryptionKey != "" {
		mac := hmac.New(sha256.New, []byte(cfg.TOTPEncryptionKey))
		mac.Write([]byte("prac2fa:email-otp:key:v1"))
		return mac.Sum(nil), nil
	}
	if strings.EqualFold(cfg.Environment, "production") {
		return nil, errors.New("EMAIL_OTP_HMAC_KEY is required in production")
	}
	key := make([]byte, 32)
	if _, err := rand.Read(key); err != nil {
		return nil, err
	}
	log.Printf("EMAIL_OTP_HMAC_KEY is not set; using an ephemeral key (development only)")
	return key, nil
}

func newMailer(cfg config.Config) (mailer.Mailer, error) {
	return mailer.New(mailer.Config{
		Transport:   cfg.MailTransport,
		Host:        cfg.SMTPHost,
		Port:        cfg.SMTPPort,
		Username:    cfg.SMTPUsername,
		Password:    cfg.SMTPPassword,
		From:        cfg.SMTPFrom,
		FromName:    cfg.SMTPFromName,
		ReplyTo:     cfg.SMTPReplyTo,
		Environment: cfg.Environment,
	}, log.Printf)
}

// emailRateLimit applies the per-identity and per-IP send limits. It returns
// false after writing the 429 response.
func (s *Server) emailRateLimit(w http.ResponseWriter, r *http.Request, tenantID, applicationID, identityID string) bool {
	checks := []struct {
		namespace string
		subject   []string
		limit     int
		window    time.Duration
	}{
		{"email-otp-identity", []string{tenantID, applicationID, identityID}, 6, 10 * time.Minute},
		{"email-otp-ip", []string{tenantID, applicationID, clientIP(r)}, 30, 10 * time.Minute},
	}
	for _, check := range checks {
		result, err := s.rateLimiter.Allow(r.Context(), check.namespace, check.subject, check.limit, check.window)
		if err != nil {
			writeError(w, http.StatusServiceUnavailable, "e-mail code limiter unavailable")
			return false
		}
		if !result.Allowed {
			setRateLimitHeaders(w, result)
			w.Header().Set("Retry-After", strconv.Itoa(result.RetryAfter))
			writeJSON(w, http.StatusTooManyRequests, map[string]any{
				"error": map[string]any{
					"message":             "too many e-mail codes requested",
					"retry_after_seconds": result.RetryAfter,
				},
			})
			return false
		}
	}
	return true
}

// emailAddressRateLimit stops one address from being mail-bombed through enrolment.
func (s *Server) emailAddressRateLimit(w http.ResponseWriter, r *http.Request, address string) bool {
	digest := sha256.Sum256([]byte(strings.ToLower(strings.TrimSpace(address))))
	result, err := s.rateLimiter.Allow(
		r.Context(),
		"email-otp-address",
		[]string{hex.EncodeToString(digest[:8])},
		4,
		time.Hour,
	)
	if err != nil {
		writeError(w, http.StatusServiceUnavailable, "e-mail code limiter unavailable")
		return false
	}
	if !result.Allowed {
		w.Header().Set("Retry-After", strconv.Itoa(result.RetryAfter))
		writeJSON(w, http.StatusTooManyRequests, map[string]any{
			"error": map[string]any{
				"message":             "too many e-mail codes requested for this address",
				"retry_after_seconds": result.RetryAfter,
			},
		})
		return false
	}
	return true
}

// writeEmailError maps emailfactor errors to HTTP. It returns true when it
// handled the error. Wrong, expired and replayed codes are all 401 with the
// same message.
func writeEmailError(w http.ResponseWriter, err error) bool {
	var cooldown *emailfactor.CooldownError
	switch {
	case err == nil:
		return false
	case errors.As(err, &cooldown):
		seconds := cooldown.RetryAfterSeconds()
		w.Header().Set("Retry-After", strconv.Itoa(seconds))
		writeJSON(w, http.StatusTooManyRequests, map[string]any{
			"error": map[string]any{
				"message":             "a code was sent recently; wait before requesting another",
				"retry_after_seconds": seconds,
			},
		})
	case errors.Is(err, emailfactor.ErrInvalidEmail):
		writeError(w, http.StatusBadRequest, "invalid e-mail address")
	case errors.Is(err, emailfactor.ErrNotFound):
		writeError(w, http.StatusNotFound, "EMAIL factor not found")
	case errors.Is(err, emailfactor.ErrEnrollmentExpired):
		writeError(w, http.StatusGone, "EMAIL enrollment has expired")
	case errors.Is(err, emailfactor.ErrInvalidState):
		writeError(w, http.StatusConflict, "EMAIL factor is not in a valid state for this action")
	case errors.Is(err, emailfactor.ErrInvalidCode):
		writeError(w, http.StatusUnauthorized, "invalid or expired e-mail code")
	case errors.Is(err, emailfactor.ErrFactorMismatch):
		writeError(w, http.StatusConflict, "EMAIL factor does not belong to the challenge identity")
	case errors.Is(err, emailfactor.ErrDeliveryFailed):
		writeError(w, http.StatusBadGateway, "the e-mail could not be sent")
	default:
		writeError(w, http.StatusInternalServerError, "e-mail factor operation failed")
	}
	return true
}

func (s *Server) recordEmailEvent(r *http.Request, tenantID, applicationID string, identityID *string, eventType string, metadata map[string]any) {
	s.recordAudit(r, &tenantID, &applicationID, identityID, eventType, metadata)
}

// ---------- application API: enrolment and management ----------

func (s *Server) enrollEmail(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	identityItem, err := s.identities.Get(r.Context(), principal.TenantID, principal.ApplicationID, identityID)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, "identity lookup failed")
		return
	}
	if identityItem.Status != identity.StatusActive {
		writeError(w, http.StatusConflict, "identity must be ACTIVE before enrolling EMAIL")
		return
	}

	var input emailfactor.EnrollInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	address := input.Email
	if strings.TrimSpace(address) == "" {
		address = identityItem.Email
	}
	normalized, err := emailfactor.NormalizeAddress(address)
	if err != nil {
		writeError(w, http.StatusBadRequest, "a valid e-mail address is required")
		return
	}

	if !s.emailRateLimit(w, r, principal.TenantID, principal.ApplicationID, identityID) ||
		!s.emailAddressRateLimit(w, r, normalized) {
		return
	}

	factor, issued, err := s.emailOTP.Enroll(
		r.Context(), principal.TenantID, principal.ApplicationID, identityItem, normalized, input.Label,
	)
	if err != nil {
		if errors.Is(err, emailfactor.ErrDeliveryFailed) {
			s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_OTP_DELIVERY_FAILED", map[string]any{
				"purpose": emailfactor.PurposeEnroll,
			})
		}
		writeEmailError(w, err)
		return
	}

	s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_ENROLLMENT_STARTED", map[string]any{
		"factor_id":  factor.ID,
		"email_hint": factor.EmailHint,
	})
	s.recordSecurityEvent(r, principal, &identityID, "EMAIL_ENROLLMENT_STARTED", "INFO", map[string]any{
		"factor_id": factor.ID,
	})

	writeJSON(w, http.StatusCreated, map[string]any{"factor": factor, "code": issued})
}

func (s *Server) resendEmailEnrollment(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}

	existing, err := s.emailOTPStoreGet(r.Context(), principal.TenantID, principal.ApplicationID, factorID)
	if writeEmailError(w, err) {
		return
	}
	if !s.emailRateLimit(w, r, principal.TenantID, principal.ApplicationID, existing.IdentityID) {
		return
	}

	factor, issued, err := s.emailOTP.ResendEnrollment(
		r.Context(), principal.TenantID, principal.ApplicationID, factorID, time.Now().UTC(),
	)
	if writeEmailError(w, err) {
		return
	}

	identityID := factor.IdentityID
	s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_ENROLLMENT_CODE_RESENT", map[string]any{
		"factor_id": factor.ID,
	})
	writeJSON(w, http.StatusOK, map[string]any{"factor": factor, "code": issued})
}

func (s *Server) activateEmail(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}
	var input emailfactor.ActivateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	factor, err := s.emailOTP.Activate(
		r.Context(), principal.TenantID, principal.ApplicationID, factorID, input.Code, time.Now().UTC(),
	)
	if err != nil {
		if errors.Is(err, emailfactor.ErrInvalidCode) {
			if existing, getErr := s.emailOTPStoreGet(r.Context(), principal.TenantID, principal.ApplicationID, factorID); getErr == nil {
				identityID := existing.IdentityID
				s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_ENROLLMENT_VERIFY_FAILED", map[string]any{
					"factor_id": factorID,
				})
			}
		}
		writeEmailError(w, err)
		return
	}

	identityID := factor.IdentityID
	s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_FACTOR_ACTIVATED", map[string]any{
		"factor_id":  factor.ID,
		"email_hint": factor.EmailHint,
	})
	s.recordSecurityEvent(r, principal, &identityID, "EMAIL_FACTOR_ACTIVATED", "INFO", map[string]any{
		"factor_id": factor.ID,
	})
	writeJSON(w, http.StatusOK, factor)
}

func (s *Server) listEmailFactors(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}
	if _, err := s.identities.Get(r.Context(), principal.TenantID, principal.ApplicationID, identityID); err != nil {
		if errors.Is(err, identity.ErrNotFound) {
			writeError(w, http.StatusNotFound, "identity not found")
			return
		}
		writeError(w, http.StatusInternalServerError, "identity lookup failed")
		return
	}
	items, err := s.emailOTP.List(r.Context(), principal.TenantID, principal.ApplicationID, identityID)
	if writeEmailError(w, err) {
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (s *Server) disableEmail(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}
	factor, err := s.emailOTP.Disable(r.Context(), principal.TenantID, principal.ApplicationID, factorID)
	if writeEmailError(w, err) {
		return
	}
	identityID := factor.IdentityID
	s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_FACTOR_DISABLED", map[string]any{
		"factor_id": factor.ID,
	})
	s.recordSecurityEvent(r, principal, &identityID, "EMAIL_FACTOR_DISABLED", "WARNING", map[string]any{
		"factor_id": factor.ID,
	})
	writeJSON(w, http.StatusOK, factor)
}

func (s *Server) emailOTPStoreGet(ctx context.Context, tenantID, applicationID, factorID string) (emailfactor.Factor, error) {
	stored, err := s.emailRepo.Get(ctx, tenantID, applicationID, factorID)
	if err != nil {
		return emailfactor.Factor{}, err
	}
	return stored.Factor, nil
}

// ---------- application API: challenge flow ----------

func (s *Server) loadPendingEmailChallenge(w http.ResponseWriter, r *http.Request, tenantID, applicationID string) (challenge.Challenge, string, bool) {
	challengeID := chi.URLParam(r, "challengeID")
	if !validUUID(challengeID) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return challenge.Challenge{}, "", false
	}
	item, err := s.challenges.Get(r.Context(), tenantID, applicationID, challengeID)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return challenge.Challenge{}, "", false
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, "challenge lookup failed")
		return challenge.Challenge{}, "", false
	}
	if item.Status != challenge.StatusPending {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return challenge.Challenge{}, "", false
	}
	if item.Method != challenge.MethodEmail {
		writeError(w, http.StatusConflict, "challenge method is not EMAIL")
		return challenge.Challenge{}, "", false
	}
	if item.IdentityID == nil {
		writeError(w, http.StatusConflict, "challenge has no resolved identity")
		return challenge.Challenge{}, "", false
	}
	return item, *item.IdentityID, true
}

// sendEmailChallenge e-mails (or re-sends) the code for an EMAIL challenge.
func (s *Server) sendEmailChallenge(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	item, identityID, ok := s.loadPendingEmailChallenge(w, r, principal.TenantID, principal.ApplicationID)
	if !ok {
		return
	}
	if !s.emailRateLimit(w, r, principal.TenantID, principal.ApplicationID, identityID) {
		return
	}

	_, issued, err := s.emailOTP.SendLoginCode(
		r.Context(), principal.TenantID, principal.ApplicationID, identityID, item.ID, item.ExpiresAt, time.Now().UTC(),
	)
	if err != nil {
		if errors.Is(err, emailfactor.ErrDeliveryFailed) {
			s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_OTP_DELIVERY_FAILED", map[string]any{
				"challenge_id": item.ID,
			})
		}
		writeEmailError(w, err)
		return
	}

	s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "EMAIL_OTP_SENT", map[string]any{
		"challenge_id": item.ID,
		"email_hint":   issued.EmailHint,
	})
	writeJSON(w, http.StatusOK, map[string]any{"sent": true, "code": issued})
}

func (s *Server) verifyEmailChallenge(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	item, identityID, ok := s.loadPendingEmailChallenge(w, r, principal.TenantID, principal.ApplicationID)
	if !ok {
		return
	}

	identityItem, err := s.identities.Get(r.Context(), principal.TenantID, principal.ApplicationID, identityID)
	if err != nil || identityItem.Status != identity.StatusActive {
		writeError(w, http.StatusConflict, "identity must be ACTIVE to verify a challenge")
		return
	}

	var input emailfactor.VerifyInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	factor, verifyErr := s.emailOTP.VerifyLogin(
		r.Context(), principal.TenantID, principal.ApplicationID, identityID, item.ID, input.Code,
	)
	if errors.Is(verifyErr, emailfactor.ErrInvalidCode) {
		updated, attemptErr := s.challenges.RecordFailedAttempt(
			r.Context(), principal.TenantID, principal.ApplicationID, item.ID,
			clientIP(r), requestIDFromContext(r.Context()), r.UserAgent(), "INVALID_EMAIL_OTP", map[string]any{},
		)
		if errors.Is(attemptErr, challenge.ErrNotPending) {
			writeError(w, http.StatusConflict, "challenge is no longer pending")
			return
		}
		if attemptErr != nil {
			writeError(w, http.StatusInternalServerError, "could not record the failed attempt")
			return
		}

		eventType, severity := "EMAIL_OTP_CHALLENGE_FAILED", "WARNING"
		if updated.Status == challenge.StatusDenied {
			eventType, severity = "EMAIL_OTP_CHALLENGE_DENIED", "HIGH"
		}
		details := map[string]any{
			"challenge_id":  updated.ID,
			"attempt_count": updated.AttemptCount,
			"status":        updated.Status,
		}
		s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, eventType, details)
		s.recordSecurityEvent(r, principal, &identityID, eventType, severity, details)

		writeJSON(w, http.StatusUnauthorized, map[string]any{
			"verified":  false,
			"challenge": updated,
			"error":     map[string]any{"message": "invalid or expired e-mail code"},
		})
		return
	}
	if writeEmailError(w, verifyErr) {
		return
	}

	approved, err := s.challenges.ApproveSuccessfulAttempt(
		r.Context(), principal.TenantID, principal.ApplicationID, item.ID,
		clientIP(r), requestIDFromContext(r.Context()), r.UserAgent(), "EMAIL_OTP_VERIFIED",
		map[string]any{"factor_id": factor.ID},
	)
	if errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, "could not approve the challenge")
		return
	}

	details := map[string]any{"challenge_id": approved.ID, "factor_id": factor.ID}
	s.recordEmailEvent(r, principal.TenantID, principal.ApplicationID, &identityID, "CHALLENGE_APPROVED_EMAIL", details)
	s.recordSecurityEvent(r, principal, &identityID, "CHALLENGE_APPROVED_EMAIL", "INFO", details)

	writeJSON(w, http.StatusOK, map[string]any{"verified": true, "challenge": approved, "factor": factor})
}

// ---------- hosted login ----------

// sendHostedEmailCode is shared by the initial challenge start and the resend endpoint.
func (s *Server) sendHostedEmailCode(w http.ResponseWriter, r *http.Request, item hostedauth.Session, challengeID string) (emailfactor.IssuedCode, bool) {
	ch, err := s.challenges.Get(r.Context(), item.TenantID, item.ApplicationID, challengeID)
	if err != nil {
		writeError(w, http.StatusConflict, "challenge state unavailable")
		return emailfactor.IssuedCode{}, false
	}
	if ch.Status != challenge.StatusPending {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return emailfactor.IssuedCode{}, false
	}
	if !s.emailRateLimit(w, r, item.TenantID, item.ApplicationID, item.IdentityID) {
		return emailfactor.IssuedCode{}, false
	}

	_, issued, err := s.emailOTP.SendLoginCode(
		r.Context(), item.TenantID, item.ApplicationID, item.IdentityID, challengeID, ch.ExpiresAt, time.Now().UTC(),
	)
	if err != nil {
		if errors.Is(err, emailfactor.ErrDeliveryFailed) {
			s.recordHostedSecurityEvent(r, item, "HOSTED_EMAIL_OTP_DELIVERY_FAILED", "WARNING", map[string]any{
				"challenge_id": challengeID,
			})
		}
		writeEmailError(w, err)
		return emailfactor.IssuedCode{}, false
	}

	identityID := item.IdentityID
	s.recordAudit(r, &item.TenantID, &item.ApplicationID, &identityID, "EMAIL_OTP_SENT", map[string]any{
		"challenge_id":      challengeID,
		"hosted_session_id": item.ID,
		"email_hint":        issued.EmailHint,
	})
	return issued, true
}

func (s *Server) resendHostedEmail(w http.ResponseWriter, r *http.Request) {
	item, _, err := s.hostedSessionFromRequest(r)
	if err != nil {
		s.writeHostedSessionError(w, err)
		return
	}
	if !s.hostedRateLimit(w, r, item) {
		return
	}
	if item.Status != hostedauth.StatusChallengeActive || item.SelectedMethod != "EMAIL" || item.ChallengeID == nil {
		writeError(w, http.StatusConflict, "e-mail challenge is not active")
		return
	}
	issued, ok := s.sendHostedEmailCode(w, r, item, *item.ChallengeID)
	if !ok {
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"sent": true, "code": issued})
}

func (s *Server) verifyHostedEmail(w http.ResponseWriter, r *http.Request) {
	item, _, err := s.hostedSessionFromRequest(r)
	if err != nil {
		s.writeHostedSessionError(w, err)
		return
	}
	if !s.hostedRateLimit(w, r, item) {
		return
	}
	if item.Status != hostedauth.StatusChallengeActive || item.SelectedMethod != "EMAIL" || item.ChallengeID == nil {
		writeError(w, http.StatusConflict, "e-mail challenge is not active")
		return
	}

	var input hostedCodeInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	factor, verifyErr := s.emailOTP.VerifyLogin(
		r.Context(), item.TenantID, item.ApplicationID, item.IdentityID, *item.ChallengeID, input.Code,
	)
	if errors.Is(verifyErr, emailfactor.ErrInvalidCode) {
		updated, attemptErr := s.challenges.RecordFailedAttempt(
			r.Context(), item.TenantID, item.ApplicationID, *item.ChallengeID,
			clientIP(r), requestIDFromContext(r.Context()), r.UserAgent(), "INVALID_EMAIL_OTP",
			map[string]any{"hosted_auth_session_id": item.ID},
		)
		if attemptErr != nil && !errors.Is(attemptErr, challenge.ErrNotPending) {
			writeError(w, http.StatusInternalServerError, "could not record the failed attempt")
			return
		}
		s.recordHostedSecurityEvent(r, item, "HOSTED_EMAIL_OTP_FAILED", "WARNING", map[string]any{
			"challenge_id": *item.ChallengeID,
			"reason":       "INVALID_EMAIL_OTP",
		})
		writeJSON(w, http.StatusUnauthorized, map[string]any{
			"error":     map[string]any{"message": "invalid or expired e-mail code"},
			"challenge": updated,
		})
		return
	}
	if writeEmailError(w, verifyErr) {
		return
	}

	approved, err := s.challenges.ApproveSuccessfulAttempt(
		r.Context(), item.TenantID, item.ApplicationID, *item.ChallengeID,
		clientIP(r), requestIDFromContext(r.Context()), r.UserAgent(), "EMAIL_OTP_VERIFIED",
		map[string]any{"factor_id": factor.ID, "hosted_auth_session_id": item.ID},
	)
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}
	if err := s.hosted.MarkApproved(r.Context(), item.ID); err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := item.IdentityID
	s.recordAudit(r, &item.TenantID, &item.ApplicationID, &identityID, "CHALLENGE_APPROVED_EMAIL", map[string]any{
		"challenge_id":      approved.ID,
		"hosted_session_id": item.ID,
		"factor_id":         factor.ID,
	})
	writeJSON(w, http.StatusOK, map[string]any{"verified": true, "challenge": approved})
}

// ---------- admin diagnostics ----------

func (s *Server) adminMailStatus(w http.ResponseWriter, r *http.Request) {
	status := map[string]any{
		"transport":               s.mailer.Transport(),
		"configured":              s.mailer.Transport() == mailer.TransportSMTP,
		"code_ttl_seconds":        int(emailfactor.CodeTTL / time.Second),
		"resend_cooldown_seconds": int(emailfactor.ResendCooldown / time.Second),
		"max_attempts":            emailfactor.MaxAttempts,
	}
	if smtpMailer, ok := s.mailer.(*mailer.SMTP); ok {
		status["host"] = smtpMailer.Host()
		status["port"] = smtpMailer.Port()
		status["from"] = smtpMailer.FromAddress()
		status["starttls_required"] = true
	}
	if s.mailer.Transport() == mailer.TransportLog {
		status["warning"] = "LOG transport prints codes to the process log; development only"
	}
	if s.mailer.Transport() == mailer.TransportDisabled {
		status["warning"] = "no SMTP_HOST configured; EMAIL codes cannot be delivered"
	}
	writeJSON(w, http.StatusOK, status)
}

type adminMailTestInput struct {
	To string `json:"to"`
}

func (s *Server) adminMailTest(w http.ResponseWriter, r *http.Request) {
	var input adminMailTestInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	to, err := emailfactor.NormalizeAddress(input.To)
	if err != nil {
		writeError(w, http.StatusBadRequest, "a valid recipient address is required")
		return
	}

	result, limitErr := s.rateLimiter.Allow(r.Context(), "admin-mail-test", []string{"global"}, 5, time.Minute)
	if limitErr != nil {
		writeError(w, http.StatusServiceUnavailable, "limiter unavailable")
		return
	}
	if !result.Allowed {
		setRateLimitHeaders(w, result)
		writeError(w, http.StatusTooManyRequests, "mail test rate limit exceeded")
		return
	}

	hint := emailfactor.MaskEmail(to)
	sendErr := s.mailer.Send(r.Context(), mailer.Message{
		To:      to,
		Subject: "Prac2FA mail test",
		Body: fmt.Sprintf(
			"This is a test message from Prac2FA (transport %s).\nIf you can read this, e-mail delivery works.\n",
			s.mailer.Transport(),
		),
	})
	if sendErr != nil {
		s.recordAudit(r, nil, nil, nil, "MAIL_TEST_FAILED", map[string]any{
			"transport": s.mailer.Transport(),
			"to_hint":   hint,
		})
		writeJSON(w, http.StatusBadGateway, map[string]any{
			"sent":      false,
			"transport": s.mailer.Transport(),
			"error":     sendErr.Error(),
		})
		return
	}

	s.recordAudit(r, nil, nil, nil, "MAIL_TEST_SENT", map[string]any{
		"transport": s.mailer.Transport(),
		"to_hint":   hint,
	})
	writeJSON(w, http.StatusOK, map[string]any{
		"sent":      true,
		"transport": s.mailer.Transport(),
		"to_hint":   hint,
	})
}
