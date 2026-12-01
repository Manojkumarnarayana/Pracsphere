package mobileauth

import (
	"fmt"
	"net/url"
	"strings"
	"time"

	"github.com/pracsphere/prac2fa/internal/device"
)

type Enrollment struct {
	ID             string    `json:"enrollment_id"`
	TenantID       string    `json:"tenant_id"`
	ApplicationID  string    `json:"application_id"`
	IdentityID     string    `json:"identity_id"`
	APIBase        string    `json:"api_base"`
	DeviceName     string    `json:"device_name"`
	SecretHash     string    `json:"secret_hash"`
	RegistrationID string    `json:"registration_id,omitempty"`
	DeviceID       string    `json:"device_id,omitempty"`
	ExpiresAt      time.Time `json:"expires_at"`
}

type BeginInput struct {
	APIBase    string `json:"api_base"`
	DeviceName string `json:"device_name,omitempty"`
}

type BeginResponse struct {
	EnrollmentID     string    `json:"enrollment_id"`
	EnrollmentSecret string    `json:"enrollment_secret"`
	PairingURI       string    `json:"pairing_uri"`
	ExpiresAt        time.Time `json:"expires_at"`
}

type ClaimInput struct {
	Secret    string         `json:"secret"`
	Name      string         `json:"name"`
	Platform  string         `json:"platform"`
	PublicKey string         `json:"public_key"`
	Metadata  map[string]any `json:"metadata,omitempty"`
}

type ClaimResponse struct {
	RegistrationID string    `json:"registration_id"`
	SigningPayload string    `json:"signing_payload"`
	KeyThumbprint  string    `json:"key_thumbprint"`
	ExpiresAt      time.Time `json:"expires_at"`
}

type CompleteInput struct {
	Secret         string `json:"secret"`
	RegistrationID string `json:"registration_id"`
	Signature      string `json:"signature"`
}

type Credential struct {
	ID            string     `json:"id"`
	TenantID      string     `json:"tenant_id"`
	ApplicationID string     `json:"application_id"`
	IdentityID    string     `json:"identity_id"`
	DeviceID      string     `json:"device_id"`
	TokenPrefix   string     `json:"token_prefix"`
	Status        string     `json:"status"`
	LastUsedAt    *time.Time `json:"last_used_at,omitempty"`
	CreatedAt     time.Time  `json:"created_at"`
	RevokedAt     *time.Time `json:"revoked_at,omitempty"`
}

type Principal struct {
	CredentialID  string `json:"credential_id"`
	TenantID      string `json:"tenant_id"`
	ApplicationID string `json:"application_id"`
	IdentityID    string `json:"identity_id"`
	DeviceID      string `json:"device_id"`
}

type CompleteResult struct {
	Device      device.Device `json:"device"`
	DeviceToken string        `json:"device_token"`
	Principal   Principal     `json:"principal"`
	APIBase     string        `json:"api_base"`
}

func NormalizeBeginInput(input BeginInput, environment string) (BeginInput, error) {
	input.APIBase = strings.TrimRight(strings.TrimSpace(input.APIBase), "/")
	input.DeviceName = strings.TrimSpace(input.DeviceName)

	if input.APIBase == "" {
		return BeginInput{}, fmt.Errorf("api_base is required")
	}
	if input.DeviceName == "" {
		input.DeviceName = "Prac2FA Authenticator"
	}
	if len(input.DeviceName) > 255 {
		return BeginInput{}, fmt.Errorf("device_name must be 255 characters or fewer")
	}

	parsed, err := url.Parse(input.APIBase)
	if err != nil || parsed.Host == "" {
		return BeginInput{}, fmt.Errorf("api_base must be an absolute HTTP(S) URL")
	}
	if parsed.Scheme != "http" && parsed.Scheme != "https" {
		return BeginInput{}, fmt.Errorf("api_base must use http or https")
	}
	if !strings.EqualFold(environment, "development") && parsed.Scheme != "https" {
		return BeginInput{}, fmt.Errorf("api_base must use https outside development")
	}
	if parsed.User != nil || parsed.Fragment != "" {
		return BeginInput{}, fmt.Errorf("api_base must not include credentials or fragments")
	}

	return input, nil
}
