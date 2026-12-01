package passkey

import (
	"crypto/sha256"
	"strings"
	"time"

	"github.com/go-webauthn/webauthn/webauthn"
)

const (
	CeremonyRegistration   = "REGISTRATION"
	CeremonyAuthentication = "AUTHENTICATION"
)

type User struct {
	IdentityID     string
	TenantID       string
	ApplicationID  string
	ExternalUserID string
	Email          string
	DisplayName    string
	Credentials    []webauthn.Credential
}

func (u User) WebAuthnID() []byte {
	sum := sha256.Sum256([]byte(
		u.TenantID + "|" + u.ApplicationID + "|" + u.IdentityID,
	))
	return sum[:]
}

func (u User) WebAuthnName() string {
	if strings.TrimSpace(u.Email) != "" {
		return u.Email
	}
	if strings.TrimSpace(u.ExternalUserID) != "" {
		return u.ExternalUserID
	}
	return u.IdentityID
}

func (u User) WebAuthnDisplayName() string {
	if strings.TrimSpace(u.DisplayName) != "" {
		return u.DisplayName
	}
	return u.WebAuthnName()
}

func (u User) WebAuthnCredentials() []webauthn.Credential {
	return u.Credentials
}

type CredentialView struct {
	FactorID       string     `json:"factor_id"`
	IdentityID     string     `json:"identity_id"`
	Label          string     `json:"label,omitempty"`
	Status         string     `json:"status"`
	CredentialID   string     `json:"credential_id"`
	RPID           string     `json:"rp_id"`
	SignCount      uint32     `json:"sign_count"`
	BackupEligible bool       `json:"backup_eligible"`
	BackupState    bool       `json:"backup_state"`
	LastUsedAt     *time.Time `json:"last_used_at,omitempty"`
	RevokedAt      *time.Time `json:"revoked_at,omitempty"`
	CreatedAt      time.Time  `json:"created_at"`
	UpdatedAt      time.Time  `json:"updated_at"`
}

type Ceremony struct {
	ID            string               `json:"id"`
	Type          string               `json:"type"`
	TenantID      string               `json:"tenant_id"`
	ApplicationID string               `json:"application_id"`
	IdentityID    string               `json:"identity_id"`
	ChallengeID   string               `json:"challenge_id,omitempty"`
	Label         string               `json:"label,omitempty"`
	Session       webauthn.SessionData `json:"session"`
	CreatedAt     time.Time            `json:"created_at"`
	ExpiresAt     time.Time            `json:"expires_at"`
}

type BeginRegistrationInput struct {
	Label string `json:"label,omitempty"`
}

type BeginResponse struct {
	CeremonyID string    `json:"ceremony_id"`
	ExpiresAt  time.Time `json:"expires_at"`
	Options    any       `json:"options"`
}

type FinishRegistrationResult struct {
	Registered bool           `json:"registered"`
	Credential CredentialView `json:"credential"`
}

type FinishAuthenticationResult struct {
	Verified   bool           `json:"verified"`
	Credential CredentialView `json:"credential"`
	Challenge  any            `json:"challenge"`
}
