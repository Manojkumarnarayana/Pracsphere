package server

import (
	"errors"
	"net/http"
	"strconv"
	"strings"

	"github.com/go-chi/chi/v5"

	"github.com/pracsphere/prac2fa/internal/challenge"
	"github.com/pracsphere/prac2fa/internal/identity"
	"github.com/pracsphere/prac2fa/internal/transactionauth"
)

func (s *Server) transactionSigningJWKS(
	w http.ResponseWriter,
	r *http.Request,
) {
	applicationID := strings.TrimSpace(chi.URLParam(r, "applicationID"))
	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid applicationID")
		return
	}
	jwks, err := s.transactions.PublicJWKS(r.Context(), applicationID)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, jwks)
}

func (s *Server) getAdminTransactionPolicy(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	item, err := s.transactions.GetPolicy(r.Context(), app.TenantID, app.ID)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateAdminTransactionPolicy(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	var input transactionauth.UpdatePolicyInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	item, err := s.transactions.UpdatePolicy(
		r.Context(), app.TenantID, app.ID, input,
	)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	tenantID := app.TenantID
	applicationID := app.ID
	s.recordAudit(
		r, &tenantID, &applicationID, nil,
		"TRANSACTION_SIGNING_POLICY_UPDATED",
		map[string]any{
			"version":                    item.Version,
			"enabled":                    item.Enabled,
			"minimum_identity_assurance": item.MinimumIdentityAssurance,
			"default_required_strength":  item.DefaultRequiredStrength,
			"payment_required_strength":  item.PaymentRequiredStrength,
			"admin_required_strength":    item.AdminRequiredStrength,
			"document_required_strength": item.DocumentRequiredStrength,
			"allow_recovery":             item.AllowRecovery,
			"transaction_ttl_seconds":    item.TransactionTTLSeconds,
			"assertion_ttl_seconds":      item.AssertionTTLSeconds,
		},
	)
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) getAdminIdentityAssurance(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	identityID := strings.TrimSpace(chi.URLParam(r, "identityID"))
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identityID")
		return
	}
	if _, err := s.identities.Get(
		r.Context(), app.TenantID, app.ID, identityID,
	); err != nil {
		if errors.Is(err, identity.ErrNotFound) {
			writeError(w, http.StatusNotFound, "identity not found")
			return
		}
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	item, err := s.transactions.GetAssurance(
		r.Context(), app.TenantID, app.ID, identityID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateAdminIdentityAssurance(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	identityID := strings.TrimSpace(chi.URLParam(r, "identityID"))
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identityID")
		return
	}
	if _, err := s.identities.Get(
		r.Context(), app.TenantID, app.ID, identityID,
	); err != nil {
		if errors.Is(err, identity.ErrNotFound) {
			writeError(w, http.StatusNotFound, "identity not found")
			return
		}
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	var input transactionauth.UpsertAssuranceInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	item, err := s.transactions.UpsertAssurance(
		r.Context(), app.TenantID, app.ID, identityID, input,
	)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	tenantID := app.TenantID
	applicationID := app.ID
	s.recordAudit(
		r, &tenantID, &applicationID, &identityID,
		"IDENTITY_ASSURANCE_UPDATED",
		map[string]any{
			"level":                   item.Level,
			"source":                  item.Source,
			"verified_attributes":     item.VerifiedAttributes,
			"evidence_reference_hash": item.EvidenceReferenceHash,
			"expires_at":              item.ExpiresAt,
		},
	)
	_ = s.transactions.RecordEvent(
		r.Context(), tenantID, applicationID, &identityID, nil,
		"IDENTITY_ASSURANCE_UPDATED",
		map[string]any{
			"level":  item.Level,
			"source": item.Source,
		},
	)
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listAdminTransactions(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	identityID := strings.TrimSpace(r.URL.Query().Get("identity_id"))
	if identityID != "" && !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity_id")
		return
	}
	limit := transactionListLimit(r)
	items, err := s.transactions.List(
		r.Context(), app.TenantID, app.ID, identityID, limit,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (s *Server) getAdminTransaction(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	transactionID := strings.TrimSpace(chi.URLParam(r, "transactionID"))
	if !validUUID(transactionID) {
		writeError(w, http.StatusBadRequest, "invalid transactionID")
		return
	}
	item, err := s.transactions.Get(
		r.Context(), app.TenantID, app.ID, transactionID,
	)
	if transactionauth.IsNotFound(err) {
		writeError(w, http.StatusNotFound, "transaction not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listAdminTransactionSigningKeys(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	jwks, err := s.transactions.JWKS(
		r.Context(), app.TenantID, app.ID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, jwks)
}

func (s *Server) rotateAdminTransactionSigningKey(
	w http.ResponseWriter,
	r *http.Request,
) {
	app, ok := s.adminApplicationFromRequest(w, r)
	if !ok {
		return
	}
	key, err := s.transactions.RotateSigningKey(
		r.Context(), app.TenantID, app.ID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	tenantID := app.TenantID
	applicationID := app.ID
	s.recordAudit(
		r, &tenantID, &applicationID, nil,
		"TRANSACTION_SIGNING_KEY_ROTATED",
		map[string]any{"kid": key.KeyID},
	)
	writeJSON(w, http.StatusCreated, map[string]any{
		"kid":        key.KeyID,
		"status":     key.Status,
		"created_at": key.CreatedAt,
	})
}

func (s *Server) getApplicationTransactionPolicy(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	item, err := s.transactions.GetPolicy(
		r.Context(), principal.TenantID, principal.ApplicationID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) getApplicationIdentityAssurance(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	identityID := strings.TrimSpace(chi.URLParam(r, "identityID"))
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identityID")
		return
	}
	if _, err := s.identities.Get(
		r.Context(), principal.TenantID, principal.ApplicationID, identityID,
	); err != nil {
		if errors.Is(err, identity.ErrNotFound) {
			writeError(w, http.StatusNotFound, "identity not found")
			return
		}
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	item, err := s.transactions.GetAssurance(
		r.Context(), principal.TenantID, principal.ApplicationID, identityID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateApplicationIdentityAssurance(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	identityID := strings.TrimSpace(chi.URLParam(r, "identityID"))
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identityID")
		return
	}
	if _, err := s.identities.Get(
		r.Context(), principal.TenantID, principal.ApplicationID, identityID,
	); err != nil {
		if errors.Is(err, identity.ErrNotFound) {
			writeError(w, http.StatusNotFound, "identity not found")
			return
		}
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	var input transactionauth.UpsertAssuranceInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	item, err := s.transactions.UpsertAssurance(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
		input,
	)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"IDENTITY_ASSURANCE_UPDATED",
		map[string]any{
			"level":                   item.Level,
			"source":                  item.Source,
			"verified_attributes":     item.VerifiedAttributes,
			"evidence_reference_hash": item.EvidenceReferenceHash,
			"expires_at":              item.ExpiresAt,
		},
	)
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) createStepUpTransaction(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	var input transactionauth.CreateTransactionInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	identityItem, ok := s.resolveTransactionIdentity(
		w, r, principal.TenantID, principal.ApplicationID,
		input.IdentityID, input.ExternalUserID,
	)
	if !ok {
		return
	}
	if identityItem.Status != identity.StatusActive {
		writeError(w, http.StatusConflict, "identity must be ACTIVE")
		return
	}

	result, err := s.transactions.Create(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityItem.ID,
		identityItem.ExternalUserID,
		input,
	)
	if err != nil {
		writeError(w, http.StatusForbidden, err.Error())
		return
	}
	transactionID := result.Transaction.ID
	identityID := identityItem.ID

	_ = s.transactions.RecordEvent(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		&identityID,
		&transactionID,
		"TRANSACTION_CREATED",
		map[string]any{
			"type":               result.Transaction.Type,
			"digest_sha256":      result.Transaction.Digest,
			"required_strength":  result.Transaction.RequiredStrength,
			"identity_assurance": result.Transaction.AssuranceLevel,
		},
	)
	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"STEP_UP_TRANSACTION_CREATED",
		map[string]any{
			"transaction_id":     transactionID,
			"type":               result.Transaction.Type,
			"digest_sha256":      result.Transaction.Digest,
			"required_strength":  result.Transaction.RequiredStrength,
			"identity_assurance": result.Transaction.AssuranceLevel,
			"expires_at":         result.Transaction.ExpiresAt,
		},
	)
	writeJSON(w, http.StatusCreated, result)
}

func (s *Server) listStepUpTransactions(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	identityID := strings.TrimSpace(r.URL.Query().Get("identity_id"))
	if identityID != "" && !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity_id")
		return
	}
	items, err := s.transactions.List(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
		transactionListLimit(r),
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (s *Server) getStepUpTransaction(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	transactionID := strings.TrimSpace(chi.URLParam(r, "transactionID"))
	if !validUUID(transactionID) {
		writeError(w, http.StatusBadRequest, "invalid transactionID")
		return
	}
	item, err := s.transactions.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		transactionID,
	)
	if transactionauth.IsNotFound(err) {
		writeError(w, http.StatusNotFound, "transaction not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) bindStepUpTransactionChallenge(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	transactionID := strings.TrimSpace(chi.URLParam(r, "transactionID"))
	if !validUUID(transactionID) {
		writeError(w, http.StatusBadRequest, "invalid transactionID")
		return
	}
	var input transactionauth.BindChallengeInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	if !validUUID(strings.TrimSpace(input.ChallengeID)) {
		writeError(w, http.StatusBadRequest, "invalid challenge_id")
		return
	}
	ch, err := s.challenges.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		input.ChallengeID,
	)
	if err != nil {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	item, err := s.transactions.BindChallenge(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		transactionID,
		ch,
	)
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}
	identityID := item.IdentityID
	_ = s.transactions.RecordEvent(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		&identityID,
		&transactionID,
		"TRANSACTION_CHALLENGE_BOUND",
		map[string]any{
			"challenge_id": ch.ID,
			"method":       ch.Method,
		},
	)
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) finalizeStepUpTransaction(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	transactionID := strings.TrimSpace(chi.URLParam(r, "transactionID"))
	if !validUUID(transactionID) {
		writeError(w, http.StatusBadRequest, "invalid transactionID")
		return
	}
	item, err := s.transactions.Finalize(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		transactionID,
	)
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}
	identityID := item.IdentityID
	_ = s.transactions.RecordEvent(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		&identityID,
		&transactionID,
		"TRANSACTION_APPROVED",
		map[string]any{
			"digest_sha256":     item.Digest,
			"challenge_id":      item.ChallengeID,
			"challenge_method":  item.ChallengeMethod,
			"assertion_key_id":  item.AssertionKeyID,
			"required_strength": item.RequiredStrength,
		},
	)
	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"STEP_UP_TRANSACTION_APPROVED",
		map[string]any{
			"transaction_id":   transactionID,
			"digest_sha256":    item.Digest,
			"challenge_id":     item.ChallengeID,
			"challenge_method": item.ChallengeMethod,
			"assertion_key_id": item.AssertionKeyID,
		},
	)
	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"STEP_UP_TRANSACTION_APPROVED",
		"INFO",
		map[string]any{
			"transaction_id": transactionID,
			"type":           item.Type,
			"digest_sha256":  item.Digest,
		},
	)
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) cancelStepUpTransaction(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	transactionID := strings.TrimSpace(chi.URLParam(r, "transactionID"))
	if !validUUID(transactionID) {
		writeError(w, http.StatusBadRequest, "invalid transactionID")
		return
	}
	item, err := s.transactions.Cancel(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		transactionID,
	)
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) verifyTransactionAssertion(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	var input struct {
		Assertion string `json:"assertion"`
	}
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	claims, err := s.transactions.VerifyAssertion(
		r.Context(), principal.ApplicationID, input.Assertion,
	)
	if err != nil {
		writeError(w, http.StatusUnauthorized, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"valid":  true,
		"claims": claims,
	})
}

func (s *Server) resolveTransactionIdentity(
	w http.ResponseWriter,
	r *http.Request,
	tenantID, applicationID, identityID, externalUserID string,
) (identity.Identity, bool) {
	identityID = strings.TrimSpace(identityID)
	externalUserID = strings.TrimSpace(externalUserID)
	var item identity.Identity
	var err error
	switch {
	case identityID != "" && externalUserID != "":
		writeError(w, http.StatusBadRequest, "provide only one of identity_id or external_user_id")
		return identity.Identity{}, false
	case identityID != "":
		if !validUUID(identityID) {
			writeError(w, http.StatusBadRequest, "invalid identity_id")
			return identity.Identity{}, false
		}
		item, err = s.identities.Get(
			r.Context(), tenantID, applicationID, identityID,
		)
	case externalUserID != "":
		item, err = s.identities.GetByExternalUserID(
			r.Context(), tenantID, applicationID, externalUserID,
		)
	default:
		writeError(w, http.StatusBadRequest, "identity_id or external_user_id is required")
		return identity.Identity{}, false
	}
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return identity.Identity{}, false
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return identity.Identity{}, false
	}
	return item, true
}

func transactionListLimit(r *http.Request) int {
	limit := 50
	raw := strings.TrimSpace(r.URL.Query().Get("limit"))
	if raw == "" {
		return limit
	}
	value, err := strconv.Atoi(raw)
	if err != nil || value < 1 || value > 200 {
		return limit
	}
	return value
}

// compile-time reference keeps the transaction server tied to challenge
// semantics used by the core factor engine.
var _ = challenge.StatusApproved
