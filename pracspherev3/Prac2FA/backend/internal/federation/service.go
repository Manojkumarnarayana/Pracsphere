package federation

import (
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"

	"github.com/google/uuid"

	"github.com/pracsphere/prac2fa/internal/hostedauth"
)

type Service struct {
	repo         *Repository
	hosted       *hostedauth.Service
	environment  string
	publicOrigin string
	stateKey     []byte
}

func NewService(
	repo *Repository,
	hosted *hostedauth.Service,
	environment string,
) (*Service, error) {
	origin := strings.TrimRight(
		strings.TrimSpace(os.Getenv("FEDERATION_PUBLIC_ORIGIN")),
		"/",
	)
	if origin == "" {
		origin = "http://localhost:8082"
	}
	parsed, err := url.Parse(origin)
	if err != nil || parsed.Scheme == "" || parsed.Host == "" {
		return nil, fmt.Errorf("FEDERATION_PUBLIC_ORIGIN must be an absolute URL")
	}
	if strings.EqualFold(environment, "production") && parsed.Scheme != "https" {
		return nil, fmt.Errorf("FEDERATION_PUBLIC_ORIGIN must use https in production")
	}

	rawKey := strings.TrimSpace(os.Getenv("FEDERATION_STATE_KEY"))
	key, err := base64.StdEncoding.DecodeString(rawKey)
	if err != nil || len(key) != 32 {
		return nil, fmt.Errorf("FEDERATION_STATE_KEY must be a base64-encoded 32-byte key")
	}

	return &Service{
		repo:         repo,
		hosted:       hosted,
		environment:  environment,
		publicOrigin: origin,
		stateKey:     key,
	}, nil
}

func (s *Service) PublicOrigin() string {
	return s.publicOrigin
}

func (s *Service) CreateProvider(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input CreateProviderInput,
) (Provider, error) {
	var err error
	input.Name = strings.TrimSpace(input.Name)
	if input.Name == "" {
		return Provider{}, fmt.Errorf("name is required")
	}
	input.Type, err = NormalizeProviderType(input.Type)
	if err != nil {
		return Provider{}, err
	}
	input.MappingMode, err = NormalizeMappingMode(input.MappingMode)
	if err != nil {
		return Provider{}, err
	}
	input.IdentityClaim = strings.TrimSpace(input.IdentityClaim)

	switch input.Type {
	case ProviderOIDC:
		if input.IdentityClaim == "" {
			input.IdentityClaim = "sub"
		}
		input.OIDCIssuer = strings.TrimRight(strings.TrimSpace(input.OIDCIssuer), "/")
		input.OIDCAuthorizationEndpoint = strings.TrimSpace(input.OIDCAuthorizationEndpoint)
		input.OIDCTokenEndpoint = strings.TrimSpace(input.OIDCTokenEndpoint)
		input.OIDCJWKSURI = strings.TrimSpace(input.OIDCJWKSURI)
		input.OIDCClientID = strings.TrimSpace(input.OIDCClientID)
		input.OIDCClientAuthMethod, err = NormalizeClientAuthMethod(input.OIDCClientAuthMethod)
		if err != nil {
			return Provider{}, err
		}
		input.OIDCScopes = NormalizeScopes(input.OIDCScopes)
		if input.OIDCIssuer == "" ||
			input.OIDCAuthorizationEndpoint == "" ||
			input.OIDCTokenEndpoint == "" ||
			input.OIDCJWKSURI == "" ||
			input.OIDCClientID == "" {
			return Provider{}, fmt.Errorf("OIDC issuer, authorization endpoint, token endpoint, JWKS URI and client ID are required")
		}
		for _, remote := range []string{
			input.OIDCIssuer,
			input.OIDCAuthorizationEndpoint,
			input.OIDCTokenEndpoint,
			input.OIDCJWKSURI,
		} {
			if err := validateRemoteURL(remote, s.environment); err != nil {
				return Provider{}, err
			}
		}
		if input.OIDCClientAuthMethod != ClientAuthNone &&
			strings.TrimSpace(input.OIDCClientSecret) == "" {
			return Provider{}, fmt.Errorf("OIDC client secret is required for confidential client authentication")
		}
		if input.MappingMode == MappingEmail &&
			input.IdentityClaim == "sub" {
			input.IdentityClaim = "email"
		}
	case ProviderSAML:
		if input.IdentityClaim == "" {
			input.IdentityClaim = "NameID"
		}
		// oidc_scopes is NOT NULL; a nil slice would insert SQL NULL.
		input.OIDCScopes = []string{}
		if err := validateSAMLMetadata(input.SAMLMetadataXML); err != nil {
			return Provider{}, err
		}
		if input.SAMLNameIDFormat == "" {
			input.SAMLNameIDFormat = "urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
		}
	}

	return s.repo.CreateProvider(ctx, tenantID, applicationID, input)
}

func (s *Service) UpdateProvider(
	ctx context.Context,
	tenantID string,
	applicationID string,
	id string,
	input UpdateProviderInput,
) (Provider, error) {
	current, err := s.repo.GetProvider(ctx, tenantID, applicationID, id)
	if err != nil {
		return Provider{}, err
	}
	if input.Status != nil {
		status := strings.ToUpper(strings.TrimSpace(*input.Status))
		if status != StatusActive && status != StatusRevoked {
			return Provider{}, fmt.Errorf("status must be ACTIVE or REVOKED")
		}
		*input.Status = status
	}
	if input.MappingMode != nil {
		value, err := NormalizeMappingMode(*input.MappingMode)
		if err != nil {
			return Provider{}, err
		}
		*input.MappingMode = value
	}
	if input.OIDCClientAuthMethod != nil {
		value, err := NormalizeClientAuthMethod(*input.OIDCClientAuthMethod)
		if err != nil {
			return Provider{}, err
		}
		*input.OIDCClientAuthMethod = value
	}
	if input.OIDCScopes != nil {
		scopes := NormalizeScopes(*input.OIDCScopes)
		input.OIDCScopes = &scopes
	}
	if input.SAMLMetadataXML != nil && current.Type == ProviderSAML {
		if err := validateSAMLMetadata(*input.SAMLMetadataXML); err != nil {
			return Provider{}, err
		}
	}
	return s.repo.UpdateProvider(ctx, tenantID, applicationID, id, input)
}

func (s *Service) ListProviders(
	ctx context.Context,
	tenantID string,
	applicationID string,
) ([]Provider, error) {
	return s.repo.ListProviders(ctx, tenantID, applicationID)
}

func (s *Service) CreateSession(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input CreateSessionInput,
) (CreatedSession, error) {
	provider, err := s.repo.GetProvider(
		ctx,
		tenantID,
		applicationID,
		strings.TrimSpace(input.ProviderID),
	)
	if err != nil {
		return CreatedSession{}, err
	}
	if provider.Status != StatusActive {
		return CreatedSession{}, ErrProvider
	}

	input.ClientID = strings.TrimSpace(input.ClientID)
	input.RedirectURI = strings.TrimSpace(input.RedirectURI)
	input.Scope = strings.Join(strings.Fields(input.Scope), " ")
	input.State = strings.TrimSpace(input.State)
	input.Nonce = strings.TrimSpace(input.Nonce)
	input.CodeChallenge = strings.TrimSpace(input.CodeChallenge)
	input.CodeChallengeMethod = strings.ToUpper(strings.TrimSpace(input.CodeChallengeMethod))
	if input.ClientID == "" || input.RedirectURI == "" || input.Scope == "" {
		return CreatedSession{}, fmt.Errorf("client_id, redirect_uri and scope are required")
	}
	if len(input.State) < 16 || len(input.Nonce) < 16 {
		return CreatedSession{}, fmt.Errorf("state and nonce must be at least 16 characters")
	}
	if input.CodeChallengeMethod != "S256" || len(input.CodeChallenge) < 43 {
		return CreatedSession{}, fmt.Errorf("PKCE S256 code_challenge is required")
	}

	token, err := randomToken("p2fa_fed_", 32)
	if err != nil {
		return CreatedSession{}, err
	}
	now := time.Now().UTC()
	item := Session{
		ID:                  uuid.NewString(),
		TenantID:            tenantID,
		ApplicationID:       applicationID,
		ProviderID:          provider.ID,
		ProviderType:        provider.Type,
		Status:              SessionPending,
		BrowserTokenPrefix:  tokenPrefix(token),
		ClientID:            input.ClientID,
		RedirectURI:         input.RedirectURI,
		Scope:               input.Scope,
		RPState:             input.State,
		RPNonce:             input.Nonce,
		CodeChallenge:       input.CodeChallenge,
		CodeChallengeMethod: input.CodeChallengeMethod,
		ExpiresAt:           now.Add(10 * time.Minute),
		CreatedAt:           now,
		UpdatedAt:           now,
	}
	if err := s.repo.CreateSession(ctx, item, token); err != nil {
		return CreatedSession{}, err
	}
	startURL := s.hosted.Origin() +
		"/federate#session=" + url.QueryEscape(item.ID) +
		"&token=" + url.QueryEscape(token)
	return CreatedSession{
		Session:      item,
		BrowserToken: token,
		StartURL:     startURL,
	}, nil
}

func (s *Service) Start(
	ctx context.Context,
	sessionID string,
	browserToken string,
) (StartResult, error) {
	item, err := s.repo.GetSessionWithToken(
		ctx,
		strings.TrimSpace(sessionID),
		strings.TrimSpace(browserToken),
	)
	if errors.Is(err, ErrNotFound) {
		// The session row exists but the presented token does not match:
		// an authentication failure, not a missing resource.
		if _, getErr := s.repo.GetSession(ctx, strings.TrimSpace(sessionID)); getErr == nil {
			return StartResult{}, ErrInvalidToken
		}
		return StartResult{}, err
	}
	if err != nil {
		return StartResult{}, err
	}
	if item.Status != SessionPending {
		return StartResult{}, ErrInvalidStatus
	}
	provider, err := s.repo.GetProvider(
		ctx,
		item.TenantID,
		item.ApplicationID,
		item.ProviderID,
	)
	if err != nil || provider.Status != StatusActive {
		return StartResult{}, ErrProvider
	}

	state := s.signedState(provider.Type, item.ID)
	switch provider.Type {
	case ProviderOIDC:
		authURL, err := url.Parse(provider.OIDCAuthorizationEndpoint)
		if err != nil {
			return StartResult{}, err
		}
		query := authURL.Query()
		query.Set("response_type", "code")
		query.Set("client_id", provider.OIDCClientID)
		query.Set(
			"redirect_uri",
			s.publicOrigin+"/api/v1/federation/callback/oidc/"+provider.ID,
		)
		query.Set("scope", strings.Join(provider.OIDCScopes, " "))
		query.Set("state", state)
		query.Set("nonce", s.derivedValue("nonce", item.ID))
		query.Set("code_challenge", pkceChallenge(s.pkceVerifier(item.ID)))
		query.Set("code_challenge_method", "S256")
		authURL.RawQuery = query.Encode()
		if err := s.repo.MarkStarted(ctx, item.ID, ""); err != nil {
			return StartResult{}, err
		}
		s.repo.RecordEvent(
			ctx,
			provider,
			&item.ID,
			nil,
			"FEDERATION_STARTED",
			"SUCCESS",
			"",
			map[string]any{"provider_type": ProviderOIDC},
		)
		return StartResult{
			AuthorizationURL: authURL.String(),
			ProviderType:     ProviderOIDC,
		}, nil
	case ProviderSAML:
		authURL, requestID, err := startSAML(provider, s.publicOrigin, state)
		if err != nil {
			return StartResult{}, err
		}
		if err := s.repo.MarkStarted(ctx, item.ID, requestID); err != nil {
			return StartResult{}, err
		}
		s.repo.RecordEvent(
			ctx,
			provider,
			&item.ID,
			nil,
			"FEDERATION_STARTED",
			"SUCCESS",
			"",
			map[string]any{"provider_type": ProviderSAML},
		)
		return StartResult{
			AuthorizationURL: authURL,
			ProviderType:     ProviderSAML,
		}, nil
	default:
		return StartResult{}, ErrProvider
	}
}

func (s *Service) CompleteOIDC(
	ctx context.Context,
	providerID string,
	state string,
	code string,
) (hostedauth.CreatedSession, error) {
	sessionID, err := s.verifyState(ProviderOIDC, state)
	if err != nil {
		return hostedauth.CreatedSession{}, err
	}
	item, err := s.repo.ClaimCallback(ctx, sessionID, providerID)
	if err != nil {
		return hostedauth.CreatedSession{}, err
	}
	provider, err := s.repo.GetProvider(
		ctx,
		item.TenantID,
		item.ApplicationID,
		providerID,
	)
	if err != nil || provider.Status != StatusActive || provider.Type != ProviderOIDC {
		s.repo.Fail(ctx, item.ID, "OIDC provider unavailable")
		return hostedauth.CreatedSession{}, ErrProvider
	}

	secret, err := s.repo.OIDCClientSecret(ctx, provider.ID)
	if err != nil {
		s.repo.Fail(ctx, item.ID, "OIDC client secret unavailable")
		return hostedauth.CreatedSession{}, err
	}
	redirectURI := s.publicOrigin + "/api/v1/federation/callback/oidc/" + provider.ID
	token, err := exchangeOIDCCode(
		ctx,
		provider,
		secret,
		strings.TrimSpace(code),
		redirectURI,
		s.pkceVerifier(item.ID),
		s.environment,
	)
	if err != nil {
		s.repo.Fail(ctx, item.ID, "OIDC token exchange failed")
		s.repo.RecordEvent(ctx, provider, &item.ID, nil, "FEDERATION_FAILED", "FAILURE", "OIDC token exchange failed", nil)
		return hostedauth.CreatedSession{}, err
	}
	claims, err := verifyOIDCIDToken(
		ctx,
		provider,
		token.IDToken,
		s.derivedValue("nonce", item.ID),
		s.environment,
	)
	if err != nil {
		s.repo.Fail(ctx, item.ID, "OIDC id_token validation failed")
		s.repo.RecordEvent(ctx, provider, &item.ID, nil, "FEDERATION_FAILED", "FAILURE", "OIDC id_token validation failed", nil)
		return hostedauth.CreatedSession{}, err
	}

	mappingValue := claimString(claims.Raw, provider.IdentityClaim)
	if provider.IdentityClaim == "sub" {
		mappingValue = claims.Sub
	}
	if provider.MappingMode == MappingEmail {
		mappingValue = claims.Email
	}
	if mappingValue == "" {
		s.repo.Fail(ctx, item.ID, "OIDC mapping claim missing")
		return hostedauth.CreatedSession{}, fmt.Errorf("%w: mapping claim %q is missing", ErrIdentity, provider.IdentityClaim)
	}

	external := ExternalIdentity{
		Subject:       claims.Sub,
		MappingValue:  mappingValue,
		Email:         claims.Email,
		EmailVerified: claims.EmailVerified,
		Claims:        claims.Raw,
	}
	return s.finish(ctx, provider, item, external)
}

func (s *Service) CompleteSAML(
	ctx context.Context,
	providerID string,
	r *http.Request,
) (hostedauth.CreatedSession, error) {
	if err := r.ParseForm(); err != nil {
		return hostedauth.CreatedSession{}, err
	}
	state := r.PostForm.Get("RelayState")
	sessionID, err := s.verifyState(ProviderSAML, state)
	if err != nil {
		return hostedauth.CreatedSession{}, err
	}
	item, err := s.repo.ClaimCallback(ctx, sessionID, providerID)
	if err != nil {
		return hostedauth.CreatedSession{}, err
	}
	provider, err := s.repo.GetProvider(
		ctx,
		item.TenantID,
		item.ApplicationID,
		providerID,
	)
	if err != nil || provider.Status != StatusActive || provider.Type != ProviderSAML {
		s.repo.Fail(ctx, item.ID, "SAML provider unavailable")
		return hostedauth.CreatedSession{}, ErrProvider
	}

	external, err := parseSAMLResponse(
		provider,
		s.publicOrigin,
		r,
		item.ExternalRequestID,
	)
	if err != nil {
		s.repo.Fail(ctx, item.ID, "SAML response validation failed")
		s.repo.RecordEvent(ctx, provider, &item.ID, nil, "FEDERATION_FAILED", "FAILURE", "SAML response validation failed", nil)
		return hostedauth.CreatedSession{}, err
	}
	return s.finish(ctx, provider, item, external)
}

func (s *Service) finish(
	ctx context.Context,
	provider Provider,
	item Session,
	external ExternalIdentity,
) (hostedauth.CreatedSession, error) {
	identityID, err := s.repo.ResolveIdentity(
		ctx,
		provider,
		external.Subject,
		external.MappingValue,
		external.EmailVerified,
	)
	if err != nil {
		s.repo.Fail(ctx, item.ID, "federated identity mapping failed")
		s.repo.RecordEvent(ctx, provider, &item.ID, nil, "FEDERATION_IDENTITY_UNRESOLVED", "FAILURE", "", map[string]any{
			"mapping_mode": provider.MappingMode,
		})
		return hostedauth.CreatedSession{}, err
	}

	hosted, err := s.hosted.CreateSession(
		ctx,
		item.TenantID,
		item.ApplicationID,
		hostedauth.CreateSessionInput{
			IdentityID:          identityID,
			ClientID:            item.ClientID,
			RedirectURI:         item.RedirectURI,
			Scope:               item.Scope,
			State:               item.RPState,
			Nonce:               item.RPNonce,
			CodeChallenge:       item.CodeChallenge,
			CodeChallengeMethod: item.CodeChallengeMethod,
		},
	)
	if err != nil {
		s.repo.Fail(ctx, item.ID, "hosted MFA session creation failed")
		return hostedauth.CreatedSession{}, err
	}
	if err := s.repo.Complete(
		ctx,
		item.ID,
		identityID,
		external.Subject,
		hosted.ID,
	); err != nil {
		return hostedauth.CreatedSession{}, err
	}
	s.repo.RecordEvent(
		ctx,
		provider,
		&item.ID,
		&identityID,
		"FEDERATION_PRIMARY_AUTHENTICATED",
		"SUCCESS",
		"",
		map[string]any{
			"provider_type": provider.Type,
			"mapping_mode":  provider.MappingMode,
		},
	)
	return hosted, nil
}

func (s *Service) SAMLMetadata(
	ctx context.Context,
	providerID string,
) ([]byte, error) {
	provider, err := s.repo.GetProviderByID(ctx, providerID)
	if err != nil {
		return nil, err
	}
	if provider.Status != StatusActive || provider.Type != ProviderSAML {
		return nil, ErrProvider
	}
	return samlMetadataXML(provider, s.publicOrigin)
}

func (s *Service) ListEvents(
	ctx context.Context,
	tenantID string,
	applicationID string,
	providerID string,
	limit int,
) ([]Event, error) {
	return s.repo.ListEvents(ctx, tenantID, applicationID, providerID, limit)
}

func (s *Service) signedState(providerType, sessionID string) string {
	prefix := "o1"
	if providerType == ProviderSAML {
		prefix = "s1"
	}
	payload := prefix + "." + base64.RawURLEncoding.EncodeToString([]byte(sessionID))
	mac := hmac.New(sha256.New, s.stateKey)
	_, _ = mac.Write([]byte(payload))
	return payload + "." + base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
}

func (s *Service) verifyState(providerType, value string) (string, error) {
	parts := strings.Split(value, ".")
	if len(parts) != 3 {
		return "", ErrInvalidState
	}
	expectedPrefix := "o1"
	if providerType == ProviderSAML {
		expectedPrefix = "s1"
	}
	if parts[0] != expectedPrefix {
		return "", ErrInvalidState
	}
	payload := parts[0] + "." + parts[1]
	macBytes, err := base64.RawURLEncoding.DecodeString(parts[2])
	if err != nil {
		return "", ErrInvalidState
	}
	mac := hmac.New(sha256.New, s.stateKey)
	_, _ = mac.Write([]byte(payload))
	if !hmac.Equal(mac.Sum(nil), macBytes) {
		return "", ErrInvalidState
	}
	sessionBytes, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return "", ErrInvalidState
	}
	sessionID := string(sessionBytes)
	if _, err := uuid.Parse(sessionID); err != nil {
		return "", ErrInvalidState
	}
	return sessionID, nil
}

func (s *Service) derivedValue(purpose, sessionID string) string {
	mac := hmac.New(sha256.New, s.stateKey)
	_, _ = mac.Write([]byte(purpose + ":" + sessionID))
	return base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
}

func (s *Service) pkceVerifier(sessionID string) string {
	return s.derivedValue("pkce", sessionID)
}

func pkceChallenge(verifier string) string {
	sum := sha256.Sum256([]byte(verifier))
	return base64.RawURLEncoding.EncodeToString(sum[:])
}

func randomToken(prefix string, bytes int) (string, error) {
	buf := make([]byte, bytes)
	if _, err := rand.Read(buf); err != nil {
		return "", err
	}
	return prefix + base64.RawURLEncoding.EncodeToString(buf), nil
}

func tokenPrefix(value string) string {
	if len(value) <= 18 {
		return value
	}
	return value[:18]
}
