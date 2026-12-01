package server

import (
	"errors"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/go-chi/chi/v5"

	"github.com/pracsphere/prac2fa/internal/challenge"
	"github.com/pracsphere/prac2fa/internal/hostedauth"
	"github.com/pracsphere/prac2fa/internal/oidc"
	"github.com/pracsphere/prac2fa/internal/sso"
)

func (s *Server) ssoCookieName() string {
	if strings.EqualFold(s.config.Environment, "production") {
		return "__Host-prac2fa_sso"
	}
	return "prac2fa_sso"
}

func (s *Server) ssoCookieToken(r *http.Request) string {
	cookie, err := r.Cookie(s.ssoCookieName())
	if err != nil {
		return ""
	}
	return strings.TrimSpace(cookie.Value)
}

func (s *Server) setSSOCookie(w http.ResponseWriter, token string, expiresAt time.Time) {
	maxAge := int(time.Until(expiresAt).Seconds())
	if maxAge < 0 {
		maxAge = 0
	}
	http.SetCookie(w, &http.Cookie{
		Name:     s.ssoCookieName(),
		Value:    token,
		Path:     "/",
		HttpOnly: true,
		Secure:   strings.EqualFold(s.config.Environment, "production"),
		SameSite: http.SameSiteLaxMode,
		Expires:  expiresAt,
		MaxAge:   maxAge,
	})
}

func (s *Server) clearSSOCookie(w http.ResponseWriter) {
	http.SetCookie(w, &http.Cookie{
		Name:     s.ssoCookieName(),
		Value:    "",
		Path:     "/",
		HttpOnly: true,
		Secure:   strings.EqualFold(s.config.Environment, "production"),
		SameSite: http.SameSiteLaxMode,
		Expires:  time.Unix(1, 0),
		MaxAge:   -1,
	})
}

func (s *Server) resumeHostedSSO(w http.ResponseWriter, r *http.Request) {
	item, browserToken, err := s.hostedSessionFromRequest(r)
	if err != nil {
		s.writeHostedSessionError(w, err)
		return
	}
	if !s.hostedRateLimit(w, r, item) {
		return
	}
	if item.Status != hostedauth.StatusPending {
		writeJSON(w, http.StatusOK, map[string]any{
			"resumed": false,
			"reason":  "hosted_session_not_pending",
		})
		return
	}

	token := s.ssoCookieToken(r)
	if token == "" {
		writeJSON(w, http.StatusOK, map[string]any{
			"resumed": false,
			"reason":  "no_sso_session",
		})
		return
	}

	result, err := s.sso.Resume(
		r.Context(),
		item.TenantID,
		item.ApplicationID,
		item.IdentityID,
		token,
		sso.ResumeRequest{
			Prompt:        item.Prompt,
			MaxAgeSeconds: item.MaxAgeSeconds,
			UserAgent:     r.UserAgent(),
		},
	)
	if err != nil {
		switch {
		case errors.Is(err, sso.ErrInvalidToken),
			errors.Is(err, sso.ErrExpired),
			errors.Is(err, sso.ErrRevoked),
			errors.Is(err, sso.ErrUserAgent):
			s.clearSSOCookie(w)
		}
		writeJSON(w, http.StatusOK, map[string]any{
			"resumed": false,
			"reason":  result.Reason,
		})
		return
	}

	bound, err := s.hosted.BindSSO(r.Context(), item.ID, browserToken, result.Session.ID)
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}
	_ = s.sso.TrackClient(r.Context(), result.Session.ID, item.OIDCClientDBID)

	identityID := item.IdentityID
	s.recordAudit(
		r,
		&item.TenantID,
		&item.ApplicationID,
		&identityID,
		"HOSTED_AUTH_SSO_RESUMED",
		map[string]any{
			"hosted_session_id": item.ID,
			"sso_session_id":    result.Session.ID,
			"client_id":         item.ClientID,
			"auth_time":         result.Session.AuthTime,
			"amr":               result.Session.AuthenticationMethod,
		},
	)
	s.recordHostedSecurityEvent(r, bound, "HOSTED_AUTH_SSO_RESUMED", "INFO", map[string]any{
		"sso_session_id": result.Session.ID,
		"client_id":      item.ClientID,
		"amr":            result.Session.AuthenticationMethod,
	})

	writeJSON(w, http.StatusOK, map[string]any{
		"resumed":   true,
		"status":    hostedauth.StatusApproved,
		"auth_time": result.Session.AuthTime,
		"amr":       result.Session.AuthenticationMethod,
	})
}

func (s *Server) establishSSOAfterMFA(
	w http.ResponseWriter,
	r *http.Request,
	item hostedauth.Session,
	ch challenge.Challenge,
) (*sso.Session, error) {
	if ch.CompletedAt == nil {
		return nil, nil
	}
	created, err := s.sso.Create(
		r.Context(),
		item.TenantID,
		item.ApplicationID,
		item.IdentityID,
		string(ch.Method),
		r.UserAgent(),
		ch.CompletedAt.UTC(),
	)
	if errors.Is(err, sso.ErrPolicyDisabled) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	_ = s.sso.TrackClient(r.Context(), created.ID, item.OIDCClientDBID)
	s.setSSOCookie(w, created.Token, created.AbsoluteExpiresAt)

	identityID := item.IdentityID
	s.recordAudit(
		r,
		&item.TenantID,
		&item.ApplicationID,
		&identityID,
		"BROWSER_SSO_SESSION_CREATED",
		map[string]any{
			"sso_session_id":        created.ID,
			"authentication_method": created.AuthenticationMethod,
			"auth_time":             created.AuthTime,
			"absolute_expires_at":   created.AbsoluteExpiresAt,
			"idle_expires_at":       created.IdleExpiresAt,
		},
	)
	return &created.Session, nil
}

func (s *Server) currentSSOForHosted(r *http.Request, item hostedauth.Session) (sso.Session, error) {
	token := s.ssoCookieToken(r)
	if token == "" {
		return sso.Session{}, sso.ErrInvalidToken
	}
	result, err := s.sso.Resume(
		r.Context(),
		item.TenantID,
		item.ApplicationID,
		item.IdentityID,
		token,
		sso.ResumeRequest{
			MaxAgeSeconds: item.MaxAgeSeconds,
			UserAgent:     r.UserAgent(),
		},
	)
	if err != nil {
		return sso.Session{}, err
	}
	if item.SSOSessionID == nil || result.Session.ID != *item.SSOSessionID {
		return sso.Session{}, sso.ErrInvalidToken
	}
	return result.Session, nil
}

func (s *Server) getAdminSSOPolicy(w http.ResponseWriter, r *http.Request) {
	tenantID := chi.URLParam(r, "tenantID")
	applicationID := chi.URLParam(r, "applicationID")
	if !validUUID(tenantID) || !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid tenant or application id")
		return
	}
	item, err := s.sso.GetPolicy(r.Context(), tenantID, applicationID)
	if err != nil {
		writeError(w, http.StatusNotFound, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateAdminSSOPolicy(w http.ResponseWriter, r *http.Request) {
	tenantID := chi.URLParam(r, "tenantID")
	applicationID := chi.URLParam(r, "applicationID")
	if !validUUID(tenantID) || !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid tenant or application id")
		return
	}
	var input sso.PolicyInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	item, err := s.sso.UpdatePolicy(r.Context(), tenantID, applicationID, input)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	s.recordAudit(r, &tenantID, &applicationID, nil, "SSO_POLICY_UPDATED", map[string]any{
		"enabled":                  item.Enabled,
		"idle_timeout_seconds":     item.IdleTimeoutSeconds,
		"absolute_timeout_seconds": item.AbsoluteTimeoutSeconds,
		"max_auth_age_seconds":     item.MaxAuthAgeSeconds,
		"require_same_user_agent":  item.RequireSameUserAgent,
		"remember_after_methods":   item.RememberAfterMethods,
	})
	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listAdminSSOSessions(w http.ResponseWriter, r *http.Request) {
	applicationID := chi.URLParam(r, "applicationID")
	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}
	app, err := s.applications.Get(r.Context(), applicationID)
	if err != nil {
		writeError(w, http.StatusNotFound, "application not found")
		return
	}
	identityID := strings.TrimSpace(r.URL.Query().Get("identity_id"))
	if identityID != "" && !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity_id")
		return
	}
	limit, offset := sessionPagination(r)
	items, err := s.sso.List(r.Context(), app.TenantID, app.ID, identityID, limit, offset)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": items, "limit": limit, "offset": offset})
}

func (s *Server) revokeAdminSSOSession(w http.ResponseWriter, r *http.Request) {
	id := chi.URLParam(r, "ssoSessionID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid sso session id")
		return
	}
	revoked, err := s.sso.RevokeByID(r.Context(), id, "ADMIN_REVOKE")
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"revoked": revoked, "sso_session_id": id})
}

func (s *Server) listApplicationSSOSessions(w http.ResponseWriter, r *http.Request) {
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
	limit, offset := sessionPagination(r)
	items, err := s.sso.List(r.Context(), principal.TenantID, principal.ApplicationID, identityID, limit, offset)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": items, "limit": limit, "offset": offset})
}

func (s *Server) revokeIdentitySessions(w http.ResponseWriter, r *http.Request) {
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
	if err != nil {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}

	ssoCount, err := s.sso.RevokeIdentity(r.Context(), principal.TenantID, principal.ApplicationID, identityID, "GLOBAL_LOGOUT")
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	oidcCount, err := s.oidc.RevokeIdentitySessions(r.Context(), principal.TenantID, principal.ApplicationID, identityID)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	id := identityItem.ID
	s.recordAudit(r, &principal.TenantID, &principal.ApplicationID, &id, "GLOBAL_LOGOUT", map[string]any{
		"browser_sso_sessions_revoked": ssoCount,
		"oidc_sessions_revoked":        oidcCount,
	})
	writeJSON(w, http.StatusOK, map[string]any{
		"revoked":                      true,
		"browser_sso_sessions_revoked": ssoCount,
		"oidc_sessions_revoked":        oidcCount,
	})
}

func (s *Server) oidcLogout(w http.ResponseWriter, r *http.Request) {
	if err := r.ParseForm(); err != nil {
		writeError(w, http.StatusBadRequest, "invalid logout request")
		return
	}
	idTokenHint := strings.TrimSpace(r.Form.Get("id_token_hint"))
	postLogoutRedirectURI := strings.TrimSpace(r.Form.Get("post_logout_redirect_uri"))
	state := strings.TrimSpace(r.Form.Get("state"))
	global := strings.EqualFold(r.Form.Get("global"), "true") || r.Form.Get("global") == "1"
	if idTokenHint == "" {
		writeError(w, http.StatusBadRequest, "id_token_hint is required")
		return
	}

	logout, err := s.oidc.ResolveLogout(r.Context(), idTokenHint, postLogoutRedirectURI, state)
	if errors.Is(err, oidc.ErrInvalidRedirectURI) {
		writeError(w, http.StatusBadRequest, "invalid post_logout_redirect_uri")
		return
	}
	if err != nil {
		writeError(w, http.StatusBadRequest, "invalid id_token_hint")
		return
	}

	if global {
		_, _ = s.oidc.RevokeIdentitySessions(r.Context(), logout.Session.TenantID, logout.Session.ApplicationID, logout.Session.IdentityID)
		_, _ = s.sso.RevokeIdentity(r.Context(), logout.Session.TenantID, logout.Session.ApplicationID, logout.Session.IdentityID, "RP_GLOBAL_LOGOUT")
	} else {
		_ = s.oidc.RevokeSession(r.Context(), logout.Session.ID)
		if logout.Session.SSOSessionID != nil {
			_, _ = s.sso.RevokeByID(r.Context(), *logout.Session.SSOSessionID, "RP_LOGOUT")
		}
	}
	if token := s.ssoCookieToken(r); token != "" {
		_, _ = s.sso.RevokeByToken(r.Context(), token, "RP_LOGOUT")
	}
	s.clearSSOCookie(w)

	identityID := logout.Session.IdentityID
	s.recordAudit(r, &logout.Session.TenantID, &logout.Session.ApplicationID, &identityID, "OIDC_LOGOUT", map[string]any{
		"oidc_session_id": logout.Session.ID,
		"client_id":       logout.Session.PublicClientID,
		"global":          global,
	})

	if logout.PostLogoutRedirectURI != "" {
		redirectURL := logout.PostLogoutRedirectURI
		if logout.State != "" {
			if value, err := appendOAuthQuery(redirectURL, map[string]string{"state": logout.State}); err == nil {
				redirectURL = value
			}
		}
		http.Redirect(w, r, redirectURL, http.StatusFound)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"logged_out": true, "global": global})
}

func sessionPagination(r *http.Request) (int, int) {
	limit := 100
	offset := 0
	if raw := strings.TrimSpace(r.URL.Query().Get("limit")); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value > 0 && value <= 200 {
			limit = value
		}
	}
	if raw := strings.TrimSpace(r.URL.Query().Get("offset")); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value >= 0 {
			offset = value
		}
	}
	return limit, offset
}
