package oidc

import (
	"errors"
	"strings"
	"time"
)

var (
	ErrNotFound              = errors.New("oidc resource not found")
	ErrClientDisabled        = errors.New("oidc client is disabled")
	ErrInvalidClient         = errors.New("invalid oidc client")
	ErrInvalidRedirectURI    = errors.New("invalid redirect uri")
	ErrInvalidScope          = errors.New("invalid oidc scope")
	ErrInvalidGrant          = errors.New("invalid oidc grant")
	ErrInvalidPKCE           = errors.New("invalid pkce verifier")
	ErrGrantAlreadyUsed      = errors.New("approved challenge already used for oidc")
	ErrRefreshReuseDetected  = errors.New("refresh token reuse detected")
	ErrSigningKeyUnavailable = errors.New("oidc signing key unavailable")
)

const (
	ClientPublic       = "PUBLIC"
	ClientConfidential = "CONFIDENTIAL"

	ClientActive   = "ACTIVE"
	ClientDisabled = "DISABLED"

	defaultAccessTTL  = 900
	defaultRefreshTTL = 604800
)

type Client struct {
	ID                     string     `json:"id"`
	TenantID               string     `json:"tenant_id"`
	ApplicationID          string     `json:"application_id"`
	ClientID               string     `json:"client_id"`
	Name                   string     `json:"name"`
	ClientType             string     `json:"client_type"`
	SecretPrefix           string     `json:"secret_prefix,omitempty"`
	RedirectURIs           []string   `json:"redirect_uris"`
	AllowedScopes          []string   `json:"allowed_scopes"`
	AccessTokenTTLSeconds  int        `json:"access_token_ttl_seconds"`
	RefreshTokenTTLSeconds int        `json:"refresh_token_ttl_seconds"`
	Status                 string     `json:"status"`
	LastUsedAt             *time.Time `json:"last_used_at,omitempty"`
	CreatedAt              time.Time  `json:"created_at"`
	UpdatedAt              time.Time  `json:"updated_at"`
}

type CreateClientInput struct {
	Name                   string   `json:"name"`
	ClientType             string   `json:"client_type"`
	RedirectURIs           []string `json:"redirect_uris"`
	AllowedScopes          []string `json:"allowed_scopes"`
	AccessTokenTTLSeconds  int      `json:"access_token_ttl_seconds,omitempty"`
	RefreshTokenTTLSeconds int      `json:"refresh_token_ttl_seconds,omitempty"`
}

type UpdateClientInput struct {
	Name                   string   `json:"name,omitempty"`
	RedirectURIs           []string `json:"redirect_uris,omitempty"`
	AllowedScopes          []string `json:"allowed_scopes,omitempty"`
	AccessTokenTTLSeconds  int      `json:"access_token_ttl_seconds,omitempty"`
	RefreshTokenTTLSeconds int      `json:"refresh_token_ttl_seconds,omitempty"`
	Status                 string   `json:"status,omitempty"`
}

type CreatedClient struct {
	Client
	ClientSecret string `json:"client_secret,omitempty"`
}

type SigningKey struct {
	ID                         string     `json:"id"`
	KID                        string     `json:"kid"`
	Algorithm                  string     `json:"algorithm"`
	PublicKey                  []byte     `json:"-"`
	PrivateKeyCiphertext       []byte     `json:"-"`
	PrivateKeyNonce            []byte     `json:"-"`
	PrivateKeyEnvelope         []byte     `json:"-"`
	PrivateKeyEnvelopeProvider string     `json:"-"`
	PrivateKeyEnvelopeKeyID    string     `json:"-"`
	Status                     string     `json:"status"`
	NotBefore                  time.Time  `json:"not_before"`
	CreatedAt                  time.Time  `json:"created_at"`
	RetiredAt                  *time.Time `json:"retired_at,omitempty"`
}

type PARInput struct {
	ClientID            string `json:"client_id"`
	ChallengeID         string `json:"challenge_id"`
	RedirectURI         string `json:"redirect_uri"`
	Scope               string `json:"scope"`
	State               string `json:"state"`
	Nonce               string `json:"nonce"`
	CodeChallenge       string `json:"code_challenge"`
	CodeChallengeMethod string `json:"code_challenge_method"`
}

type SSOAuthorizationInput struct {
	ClientID             string
	IdentityID           string
	SSOSessionID         string
	AuthenticationMethod string
	AuthTime             time.Time
	RedirectURI          string
	Scope                string
	State                string
	Nonce                string
	CodeChallenge        string
	CodeChallengeMethod  string
}

type PARRequest struct {
	ID                   string
	TenantID             string
	ApplicationID        string
	ClientDBID           string
	PublicClientID       string
	IdentityID           string
	ChallengeID          *string
	SSOSessionID         *string
	AuthenticationMethod string
	AuthTime             time.Time
	RedirectURI          string
	Scopes               []string
	State                string
	Nonce                string
	CodeChallenge        string
	CodeChallengeMethod  string
	ExpiresAt            time.Time
	ConsumedAt           *time.Time
	CreatedAt            time.Time
}

type AuthorizationCode struct {
	ID                   string
	PARID                string
	TenantID             string
	ApplicationID        string
	ClientDBID           string
	PublicClientID       string
	IdentityID           string
	ChallengeID          *string
	SSOSessionID         *string
	AuthenticationMethod string
	AuthTime             time.Time
	RedirectURI          string
	Scopes               []string
	Nonce                string
	CodeChallenge        string
	CodeChallengeMethod  string
	ExpiresAt            time.Time
	ConsumedAt           *time.Time
	CreatedAt            time.Time
}

type Session struct {
	ID                   string
	TenantID             string
	ApplicationID        string
	ClientDBID           string
	PublicClientID       string
	IdentityID           string
	ChallengeID          *string
	SSOSessionID         *string
	Scopes               []string
	AuthenticationMethod string
	AuthTime             time.Time
	CreatedAt            time.Time
	RevokedAt            *time.Time
}

type AccessPrincipal struct {
	TokenID       string    `json:"token_id"`
	SessionID     string    `json:"session_id"`
	TenantID      string    `json:"tenant_id"`
	ApplicationID string    `json:"application_id"`
	ClientDBID    string    `json:"client_db_id"`
	ClientID      string    `json:"client_id"`
	IdentityID    string    `json:"identity_id"`
	Scopes        []string  `json:"scopes"`
	ExpiresAt     time.Time `json:"expires_at"`
}

type TokenResponse struct {
	AccessToken  string `json:"access_token"`
	TokenType    string `json:"token_type"`
	ExpiresIn    int    `json:"expires_in"`
	RefreshToken string `json:"refresh_token,omitempty"`
	IDToken      string `json:"id_token,omitempty"`
	Scope        string `json:"scope"`
}

type Discovery struct {
	Issuer                            string   `json:"issuer"`
	AuthorizationEndpoint             string   `json:"authorization_endpoint"`
	TokenEndpoint                     string   `json:"token_endpoint"`
	UserInfoEndpoint                  string   `json:"userinfo_endpoint"`
	JWKSURI                           string   `json:"jwks_uri"`
	IntrospectionEndpoint             string   `json:"introspection_endpoint"`
	RevocationEndpoint                string   `json:"revocation_endpoint"`
	EndSessionEndpoint                string   `json:"end_session_endpoint"`
	ResponseTypesSupported            []string `json:"response_types_supported"`
	ResponseModesSupported            []string `json:"response_modes_supported"`
	GrantTypesSupported               []string `json:"grant_types_supported"`
	SubjectTypesSupported             []string `json:"subject_types_supported"`
	IDTokenSigningAlgValuesSupported  []string `json:"id_token_signing_alg_values_supported"`
	ScopesSupported                   []string `json:"scopes_supported"`
	ClaimsSupported                   []string `json:"claims_supported"`
	CodeChallengeMethodsSupported     []string `json:"code_challenge_methods_supported"`
	TokenEndpointAuthMethodsSupported []string `json:"token_endpoint_auth_methods_supported"`
}

type JWK struct {
	Kty string `json:"kty"`
	Crv string `json:"crv"`
	Use string `json:"use"`
	Alg string `json:"alg"`
	Kid string `json:"kid"`
	X   string `json:"x"`
}

type JWKS struct {
	Keys []JWK `json:"keys"`
}

func NormalizeClientInput(input CreateClientInput) (CreateClientInput, error) {
	input.Name = strings.TrimSpace(input.Name)
	input.ClientType = strings.ToUpper(strings.TrimSpace(input.ClientType))
	if input.ClientType == "" {
		input.ClientType = ClientConfidential
	}
	if input.Name == "" {
		return CreateClientInput{}, errors.New("name is required")
	}
	if input.ClientType != ClientPublic && input.ClientType != ClientConfidential {
		return CreateClientInput{}, errors.New("client_type must be PUBLIC or CONFIDENTIAL")
	}
	if input.AccessTokenTTLSeconds == 0 {
		input.AccessTokenTTLSeconds = defaultAccessTTL
	}
	if input.RefreshTokenTTLSeconds == 0 {
		input.RefreshTokenTTLSeconds = defaultRefreshTTL
	}
	if input.AccessTokenTTLSeconds < 60 || input.AccessTokenTTLSeconds > 3600 {
		return CreateClientInput{}, errors.New("access_token_ttl_seconds must be between 60 and 3600")
	}
	if input.RefreshTokenTTLSeconds < 3600 || input.RefreshTokenTTLSeconds > 2592000 {
		return CreateClientInput{}, errors.New("refresh_token_ttl_seconds must be between 3600 and 2592000")
	}
	return input, nil
}

func HasScope(scopes []string, target string) bool {
	for _, scope := range scopes {
		if scope == target {
			return true
		}
	}
	return false
}
