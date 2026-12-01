package adminrbac

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"fmt"
	"net/mail"
	"strings"
	"time"
)

const (
	RoleOrgOwner         = "ORG_OWNER"
	RoleOrgAdmin         = "ORG_ADMIN"
	RoleApplicationAdmin = "APPLICATION_ADMIN"
	RoleSecurityReviewer = "SECURITY_REVIEWER"
	RoleReadOnlyAuditor  = "READ_ONLY_AUDITOR"
)

const (
	PermissionTenantRead               = "tenant.read"
	PermissionTenantManage             = "tenant.manage"
	PermissionApplicationRead          = "application.read"
	PermissionApplicationManage        = "application.manage"
	PermissionAPIKeysManage            = "api_keys.manage"
	PermissionSecurityRead             = "security.read"
	PermissionSecurityManage           = "security.manage"
	PermissionSecurityOperationsRead   = "security_operations.read"
	PermissionSecurityOperationsManage = "security_operations.manage"
	PermissionSecurityOperationsExport = "security_operations.export"
	PermissionAuditRead                = "audit.read"
	PermissionOIDCManage               = "oidc.manage"
	PermissionGovernanceManage         = "governance.manage"
	PermissionSessionsManage           = "sessions.manage"
	PermissionWebhooksManage           = "webhooks.manage"
	PermissionDelegationManage         = "delegation.manage"
	PermissionPrivilegedApprove        = "privileged.approve"
	PermissionOperationsRead           = "operations.read"
	PermissionDirectoryRead            = "directory.read"
	PermissionDirectoryManage          = "directory.manage"
	PermissionFederationRead           = "federation.read"
	PermissionFederationManage         = "federation.manage"
	PermissionConditionalAccessRead    = "conditional_access.read"
	PermissionConditionalAccessManage  = "conditional_access.manage"
	PermissionTransactionRead          = "transaction.read"
	PermissionTransactionManage        = "transaction.manage"
)

type Role struct {
	ID          string   `json:"id"`
	RoleKey     string   `json:"role_key"`
	Name        string   `json:"name"`
	Description string   `json:"description"`
	Permissions []string `json:"permissions"`
	System      bool     `json:"system"`
}

type Membership struct {
	ID                          string     `json:"id"`
	AccountID                   string     `json:"account_id"`
	Email                       string     `json:"email"`
	DisplayName                 string     `json:"display_name,omitempty"`
	TenantID                    string     `json:"tenant_id"`
	ApplicationID               *string    `json:"application_id,omitempty"`
	AuthenticationApplicationID string     `json:"authentication_application_id"`
	IdentityID                  string     `json:"identity_id"`
	RoleID                      string     `json:"role_id"`
	RoleKey                     string     `json:"role_key"`
	RoleName                    string     `json:"role_name"`
	Permissions                 []string   `json:"permissions"`
	Status                      string     `json:"status"`
	ExpiresAt                   *time.Time `json:"expires_at,omitempty"`
	CreatedAt                   time.Time  `json:"created_at"`
	UpdatedAt                   time.Time  `json:"updated_at"`
	RevokedAt                   *time.Time `json:"revoked_at,omitempty"`
}

type Invitation struct {
	ID                          string     `json:"id"`
	TenantID                    string     `json:"tenant_id"`
	ApplicationID               *string    `json:"application_id,omitempty"`
	AuthenticationApplicationID string     `json:"authentication_application_id"`
	IdentityID                  string     `json:"identity_id"`
	Email                       string     `json:"email"`
	RoleID                      string     `json:"role_id"`
	RoleKey                     string     `json:"role_key"`
	RoleName                    string     `json:"role_name"`
	TokenPrefix                 string     `json:"token_prefix"`
	Status                      string     `json:"status"`
	ExpiresAt                   time.Time  `json:"expires_at"`
	CreatedAt                   time.Time  `json:"created_at"`
	AcceptedAt                  *time.Time `json:"accepted_at,omitempty"`
	RevokedAt                   *time.Time `json:"revoked_at,omitempty"`
}

type InvitationSecret struct {
	Invitation
	InvitationToken string `json:"invitation_token"`
	InvitationURL   string `json:"invitation_url,omitempty"`
}

type Session struct {
	ID           string     `json:"id"`
	MembershipID string     `json:"membership_id"`
	AccountID    string     `json:"account_id"`
	TokenPrefix  string     `json:"token_prefix"`
	Status       string     `json:"status"`
	ChallengeID  string     `json:"challenge_id"`
	AuthTime     time.Time  `json:"auth_time"`
	ExpiresAt    time.Time  `json:"expires_at"`
	LastSeenAt   *time.Time `json:"last_seen_at,omitempty"`
	CreatedAt    time.Time  `json:"created_at"`
	RevokedAt    *time.Time `json:"revoked_at,omitempty"`
}

type SessionSecret struct {
	Session
	SessionToken string `json:"session_token"`
}

type Principal struct {
	Root          bool       `json:"root"`
	SessionID     string     `json:"session_id,omitempty"`
	AccountID     string     `json:"account_id,omitempty"`
	MembershipID  string     `json:"membership_id,omitempty"`
	Email         string     `json:"email,omitempty"`
	DisplayName   string     `json:"display_name,omitempty"`
	TenantID      string     `json:"tenant_id,omitempty"`
	ApplicationID *string    `json:"application_id,omitempty"`
	RoleKey       string     `json:"role_key,omitempty"`
	RoleName      string     `json:"role_name,omitempty"`
	Permissions   []string   `json:"permissions,omitempty"`
	AuthTime      *time.Time `json:"auth_time,omitempty"`
	ExpiresAt     *time.Time `json:"expires_at,omitempty"`
}

type CreateInvitationInput struct {
	TenantID                    string  `json:"tenant_id"`
	ApplicationID               *string `json:"application_id,omitempty"`
	AuthenticationApplicationID string  `json:"authentication_application_id"`
	IdentityID                  string  `json:"identity_id"`
	Email                       string  `json:"email"`
	RoleKey                     string  `json:"role_key"`
	ExpiresInSeconds            int     `json:"expires_in_seconds,omitempty"`
}

type AcceptInvitationInput struct {
	InvitationToken string `json:"invitation_token"`
	ChallengeID     string `json:"challenge_id"`
}

type LoginInput struct {
	MembershipID string `json:"membership_id"`
	ChallengeID  string `json:"challenge_id"`
}

type PrivilegedAction struct {
	ID                     string     `json:"id"`
	MembershipID           string     `json:"membership_id"`
	TenantID               string     `json:"tenant_id"`
	ApplicationID          *string    `json:"application_id,omitempty"`
	Method                 string     `json:"method"`
	Path                   string     `json:"path"`
	PayloadSHA256          string     `json:"payload_sha256"`
	Reason                 string     `json:"reason"`
	Status                 string     `json:"status"`
	ExpiresAt              time.Time  `json:"expires_at"`
	ApprovedByMembershipID *string    `json:"approved_by_membership_id,omitempty"`
	ApprovedByRoot         bool       `json:"approved_by_root"`
	CreatedAt              time.Time  `json:"created_at"`
	ApprovedAt             *time.Time `json:"approved_at,omitempty"`
	DeniedAt               *time.Time `json:"denied_at,omitempty"`
	ConsumedAt             *time.Time `json:"consumed_at,omitempty"`
}

type CreatePrivilegedActionInput struct {
	Method        string  `json:"method"`
	Path          string  `json:"path"`
	Payload       string  `json:"payload"`
	Reason        string  `json:"reason"`
	ApplicationID *string `json:"application_id,omitempty"`
}

func NormalizeEmail(value string) (string, error) {
	value = strings.ToLower(strings.TrimSpace(value))
	if value == "" {
		return "", fmt.Errorf("email is required")
	}
	if len(value) > 320 {
		return "", fmt.Errorf("email is too long")
	}
	parsed, err := mail.ParseAddress(value)
	if err != nil || !strings.EqualFold(parsed.Address, value) {
		return "", fmt.Errorf("email is invalid")
	}
	return value, nil
}

func HasPermission(principal Principal, permission string) bool {
	if principal.Root {
		return true
	}
	for _, value := range principal.Permissions {
		if value == permission {
			return true
		}
	}
	return false
}

func NewSecret(prefix string, bytes int) (string, []byte, error) {
	if bytes < 16 {
		bytes = 32
	}
	buf := make([]byte, bytes)
	if _, err := rand.Read(buf); err != nil {
		return "", nil, fmt.Errorf("generate credential: %w", err)
	}
	raw := prefix + base64.RawURLEncoding.EncodeToString(buf)
	sum := sha256.Sum256([]byte(raw))
	return raw, sum[:], nil
}

func HashSecret(value string) []byte {
	sum := sha256.Sum256([]byte(value))
	return sum[:]
}

func HashHex(value []byte) string {
	return hex.EncodeToString(value)
}

func PayloadHash(payload []byte) []byte {
	sum := sha256.Sum256(payload)
	return sum[:]
}

func NormalizeMethod(value string) (string, error) {
	value = strings.ToUpper(strings.TrimSpace(value))
	switch value {
	case "POST", "PUT", "PATCH", "DELETE":
		return value, nil
	default:
		return "", fmt.Errorf("method must be POST, PUT, PATCH, or DELETE")
	}
}

func NormalizePath(value string) (string, error) {
	value = strings.TrimSpace(value)
	if value == "" || !strings.HasPrefix(value, "/api/v1/admin/") {
		return "", fmt.Errorf("path must start with /api/v1/admin/")
	}
	if strings.Contains(value, "?") || strings.Contains(value, "#") {
		return "", fmt.Errorf("path must not contain query or fragment")
	}
	if len(value) > 1000 {
		return "", fmt.Errorf("path is too long")
	}
	return value, nil
}
