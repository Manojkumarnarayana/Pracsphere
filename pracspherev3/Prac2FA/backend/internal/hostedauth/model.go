package hostedauth

import (
	"errors"
	"strings"
	"time"
)

var (
	ErrNotFound           = errors.New("hosted authentication session not found")
	ErrExpired            = errors.New("hosted authentication session expired")
	ErrInvalidToken       = errors.New("invalid hosted authentication token")
	ErrInvalidClient      = errors.New("invalid oidc client")
	ErrInvalidRedirectURI = errors.New("invalid redirect uri")
	ErrInvalidScope       = errors.New("invalid scope")
	ErrSessionState       = errors.New("invalid hosted authentication session state")
	ErrMethodUnavailable  = errors.New("authentication method unavailable")
)

const (
	StatusPending         = "PENDING"
	StatusChallengeActive = "CHALLENGE_ACTIVE"
	StatusApproved        = "APPROVED"
	StatusCompleted       = "COMPLETED"
	StatusCancelled       = "CANCELLED"
	StatusExpired         = "EXPIRED"
)

var supportedMethods = []string{"PASSKEY", "PUSH", "TOTP", "EMAIL", "SMS", "RECOVERY"}

type Branding struct {
	TenantID             string    `json:"tenant_id"`
	ApplicationID        string    `json:"application_id"`
	DisplayName          string    `json:"display_name"`
	LogoURL              string    `json:"logo_url,omitempty"`
	PrimaryColor         string    `json:"primary_color"`
	BackgroundColor      string    `json:"background_color"`
	SupportURL           string    `json:"support_url,omitempty"`
	PrivacyURL           string    `json:"privacy_url,omitempty"`
	TermsURL             string    `json:"terms_url,omitempty"`
	AllowMethodSelection bool      `json:"allow_method_selection"`
	DefaultMethod        string    `json:"default_method"`
	MethodOrder          []string  `json:"method_order"`
	UpdatedAt            time.Time `json:"updated_at"`
}

type BrandingInput struct {
	DisplayName          string   `json:"display_name"`
	LogoURL              string   `json:"logo_url,omitempty"`
	PrimaryColor         string   `json:"primary_color,omitempty"`
	BackgroundColor      string   `json:"background_color,omitempty"`
	SupportURL           string   `json:"support_url,omitempty"`
	PrivacyURL           string   `json:"privacy_url,omitempty"`
	TermsURL             string   `json:"terms_url,omitempty"`
	AllowMethodSelection *bool    `json:"allow_method_selection,omitempty"`
	DefaultMethod        string   `json:"default_method,omitempty"`
	MethodOrder          []string `json:"method_order,omitempty"`
}

type CreateSessionInput struct {
	IdentityID          string `json:"identity_id"`
	ClientID            string `json:"client_id"`
	RedirectURI         string `json:"redirect_uri"`
	Scope               string `json:"scope"`
	State               string `json:"state"`
	Nonce               string `json:"nonce"`
	CodeChallenge       string `json:"code_challenge"`
	CodeChallengeMethod string `json:"code_challenge_method"`
	Prompt              string `json:"prompt,omitempty"`
	MaxAgeSeconds       *int   `json:"max_age_seconds,omitempty"`
}

type Session struct {
	ID                    string     `json:"id"`
	TenantID              string     `json:"tenant_id"`
	ApplicationID         string     `json:"application_id"`
	IdentityID            string     `json:"identity_id"`
	OIDCClientDBID        string     `json:"-"`
	ClientID              string     `json:"client_id"`
	RedirectURI           string     `json:"redirect_uri"`
	Scope                 string     `json:"scope"`
	State                 string     `json:"-"`
	Nonce                 string     `json:"-"`
	CodeChallenge         string     `json:"-"`
	CodeChallengeMethod   string     `json:"-"`
	Prompt                string     `json:"-"`
	MaxAgeSeconds         *int       `json:"-"`
	BrowserTokenPrefix    string     `json:"-"`
	Status                string     `json:"status"`
	SelectedMethod        string     `json:"selected_method,omitempty"`
	ChallengeID           *string    `json:"challenge_id,omitempty"`
	SSOSessionID          *string    `json:"sso_session_id,omitempty"`
	SSOResumedAt          *time.Time `json:"sso_resumed_at,omitempty"`
	AuthorizationRedirect string     `json:"-"`
	ExpiresAt             time.Time  `json:"expires_at"`
	CompletedAt           *time.Time `json:"completed_at,omitempty"`
	CreatedAt             time.Time  `json:"created_at"`
	UpdatedAt             time.Time  `json:"updated_at"`
}

type CreatedSession struct {
	Session
	BrowserToken string `json:"browser_token"`
	HostedURL    string `json:"hosted_url"`
}

type PublicView struct {
	ID               string    `json:"id"`
	Status           string    `json:"status"`
	SelectedMethod   string    `json:"selected_method,omitempty"`
	ChallengeID      *string   `json:"challenge_id,omitempty"`
	ChallengeStatus  string    `json:"challenge_status,omitempty"`
	SSOResumed       bool      `json:"sso_resumed"`
	Prompt           string    `json:"prompt,omitempty"`
	MaxAgeSeconds    *int      `json:"max_age_seconds,omitempty"`
	IdentityDisplay  string    `json:"identity_display"`
	AvailableMethods []string  `json:"available_methods"`
	Branding         Branding  `json:"branding"`
	ExpiresAt        time.Time `json:"expires_at"`
}

type ClientContext struct {
	DBID          string
	ClientID      string
	RedirectURIs  []string
	AllowedScopes []string
	Status        string
}

func NormalizeMethod(value string) (string, error) {
	value = strings.ToUpper(strings.TrimSpace(value))
	for _, method := range supportedMethods {
		if value == method {
			return value, nil
		}
	}
	return "", ErrMethodUnavailable
}

func SupportedMethods() []string {
	return append([]string(nil), supportedMethods...)
}
