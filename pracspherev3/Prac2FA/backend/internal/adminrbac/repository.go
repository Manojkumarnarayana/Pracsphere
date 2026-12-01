package adminrbac

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

var ErrNotFound = errors.New("admin RBAC resource not found")
var ErrConflict = errors.New("admin RBAC conflict")

type Repository struct{ db *pgxpool.Pool }

func NewRepository(db *pgxpool.Pool) *Repository { return &Repository{db: db} }

func (r *Repository) DB() *pgxpool.Pool { return r.db }

func (r *Repository) ListRoles(ctx context.Context) ([]Role, error) {
	rows, err := r.db.Query(ctx, `SELECT id,role_key,name,description,permissions,system FROM admin_roles ORDER BY role_key`)
	if err != nil {
		return nil, fmt.Errorf("list roles: %w", err)
	}
	defer rows.Close()
	out := []Role{}
	for rows.Next() {
		var x Role
		if err := rows.Scan(&x.ID, &x.RoleKey, &x.Name, &x.Description, &x.Permissions, &x.System); err != nil {
			return nil, err
		}
		out = append(out, x)
	}
	return out, rows.Err()
}

func (r *Repository) GetRoleByKey(ctx context.Context, key string) (Role, error) {
	var x Role
	err := r.db.QueryRow(ctx, `SELECT id,role_key,name,description,permissions,system FROM admin_roles WHERE role_key=$1`, key).
		Scan(&x.ID, &x.RoleKey, &x.Name, &x.Description, &x.Permissions, &x.System)
	if errors.Is(err, pgx.ErrNoRows) {
		return Role{}, ErrNotFound
	}
	return x, err
}

func (r *Repository) CreateInvitation(ctx context.Context, in CreateInvitationInput, role Role, prefix string, hash []byte, exp time.Time, inviter *string) (Invitation, error) {
	var x Invitation
	err := r.db.QueryRow(ctx, `
INSERT INTO admin_invitations
(tenant_id,application_id,authentication_application_id,identity_id,email,role_id,token_prefix,token_hash,status,expires_at,invited_by_account_id)
VALUES($1,$2,$3,$4,$5,$6,$7,$8,'PENDING',$9,$10)
RETURNING id,tenant_id,application_id,authentication_application_id,identity_id,email,role_id,$11::text,$12::text,token_prefix,status,expires_at,created_at,accepted_at,revoked_at`,
		in.TenantID, in.ApplicationID, in.AuthenticationApplicationID, in.IdentityID, in.Email, role.ID, prefix, hash, exp, inviter, role.RoleKey, role.Name).
		Scan(&x.ID, &x.TenantID, &x.ApplicationID, &x.AuthenticationApplicationID, &x.IdentityID, &x.Email, &x.RoleID, &x.RoleKey, &x.RoleName, &x.TokenPrefix, &x.Status, &x.ExpiresAt, &x.CreatedAt, &x.AcceptedAt, &x.RevokedAt)
	return x, err
}

func (r *Repository) GetInvitationByToken(ctx context.Context, id string, hash []byte) (Invitation, error) {
	var x Invitation
	err := r.db.QueryRow(ctx, `
SELECT i.id,i.tenant_id,i.application_id,i.authentication_application_id,i.identity_id,i.email,i.role_id,r.role_key,r.name,i.token_prefix,i.status,i.expires_at,i.created_at,i.accepted_at,i.revoked_at
FROM admin_invitations i JOIN admin_roles r ON r.id=i.role_id
WHERE i.id=$1 AND i.token_hash=$2`, id, hash).
		Scan(&x.ID, &x.TenantID, &x.ApplicationID, &x.AuthenticationApplicationID, &x.IdentityID, &x.Email, &x.RoleID, &x.RoleKey, &x.RoleName, &x.TokenPrefix, &x.Status, &x.ExpiresAt, &x.CreatedAt, &x.AcceptedAt, &x.RevokedAt)
	if errors.Is(err, pgx.ErrNoRows) {
		return Invitation{}, ErrNotFound
	}
	return x, err
}

func (r *Repository) ListInvitations(ctx context.Context, tenant string, app *string) ([]Invitation, error) {
	rows, err := r.db.Query(ctx, `
SELECT i.id,i.tenant_id,i.application_id,i.authentication_application_id,i.identity_id,i.email,i.role_id,r.role_key,r.name,i.token_prefix,i.status,i.expires_at,i.created_at,i.accepted_at,i.revoked_at
FROM admin_invitations i JOIN admin_roles r ON r.id=i.role_id
WHERE i.tenant_id=$1 AND ($2::uuid IS NULL OR i.application_id=$2::uuid)
ORDER BY i.created_at DESC LIMIT 500`, tenant, app)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []Invitation{}
	for rows.Next() {
		var x Invitation
		if err := rows.Scan(&x.ID, &x.TenantID, &x.ApplicationID, &x.AuthenticationApplicationID, &x.IdentityID, &x.Email, &x.RoleID, &x.RoleKey, &x.RoleName, &x.TokenPrefix, &x.Status, &x.ExpiresAt, &x.CreatedAt, &x.AcceptedAt, &x.RevokedAt); err != nil {
			return nil, err
		}
		out = append(out, x)
	}
	return out, rows.Err()
}

func (r *Repository) RevokeInvitation(ctx context.Context, id, tenant string) error {
	tag, err := r.db.Exec(ctx, `UPDATE admin_invitations SET status='REVOKED',revoked_at=NOW() WHERE id=$1 AND tenant_id=$2 AND status='PENDING'`, id, tenant)
	if err != nil {
		return err
	}
	if tag.RowsAffected() != 1 {
		return ErrNotFound
	}
	return nil
}

func scanMembership(row pgx.Row) (Membership, error) {
	var x Membership
	err := row.Scan(&x.ID, &x.AccountID, &x.Email, &x.DisplayName, &x.TenantID, &x.ApplicationID, &x.AuthenticationApplicationID, &x.IdentityID, &x.RoleID, &x.RoleKey, &x.RoleName, &x.Permissions, &x.Status, &x.ExpiresAt, &x.CreatedAt, &x.UpdatedAt, &x.RevokedAt)
	if errors.Is(err, pgx.ErrNoRows) {
		return Membership{}, ErrNotFound
	}
	return x, err
}

const membershipSelect = `
SELECT m.id,m.account_id,a.email,COALESCE(a.display_name,''),m.tenant_id,m.application_id,m.authentication_application_id,m.identity_id,m.role_id,r.role_key,r.name,r.permissions,m.status,m.expires_at,m.created_at,m.updated_at,m.revoked_at
FROM admin_memberships m JOIN admin_accounts a ON a.id=m.account_id JOIN admin_roles r ON r.id=m.role_id`

func (r *Repository) GetMembership(ctx context.Context, id string) (Membership, error) {
	return scanMembership(r.db.QueryRow(ctx, membershipSelect+` WHERE m.id=$1`, id))
}

func (r *Repository) ListMemberships(ctx context.Context, tenant string, app *string) ([]Membership, error) {
	rows, err := r.db.Query(ctx, membershipSelect+` WHERE m.tenant_id=$1 AND ($2::uuid IS NULL OR m.application_id=$2::uuid) ORDER BY m.created_at DESC LIMIT 500`, tenant, app)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []Membership{}
	for rows.Next() {
		var x Membership
		if err := rows.Scan(&x.ID, &x.AccountID, &x.Email, &x.DisplayName, &x.TenantID, &x.ApplicationID, &x.AuthenticationApplicationID, &x.IdentityID, &x.RoleID, &x.RoleKey, &x.RoleName, &x.Permissions, &x.Status, &x.ExpiresAt, &x.CreatedAt, &x.UpdatedAt, &x.RevokedAt); err != nil {
			return nil, err
		}
		out = append(out, x)
	}
	return out, rows.Err()
}

func (r *Repository) AcceptInvitation(ctx context.Context, inv Invitation, displayName, challengeID string, authTime time.Time, prefix string, hash []byte, exp time.Time) (Membership, Session, error) {
	tx, err := r.db.Begin(ctx)
	if err != nil {
		return Membership{}, Session{}, err
	}
	defer func() { _ = tx.Rollback(ctx) }()
	var account string
	if err = tx.QueryRow(ctx, `INSERT INTO admin_accounts(email,display_name,status) VALUES($1,NULLIF($2,''),'ACTIVE') ON CONFLICT((LOWER(email))) DO UPDATE SET display_name=COALESCE(NULLIF(EXCLUDED.display_name,''),admin_accounts.display_name),updated_at=NOW() RETURNING id`, inv.Email, displayName).Scan(&account); err != nil {
		return Membership{}, Session{}, err
	}
	var membershipID string
	err = tx.QueryRow(ctx, `INSERT INTO admin_memberships(account_id,tenant_id,application_id,authentication_application_id,identity_id,role_id,status) VALUES($1,$2,$3,$4,$5,$6,'ACTIVE') RETURNING id`, account, inv.TenantID, inv.ApplicationID, inv.AuthenticationApplicationID, inv.IdentityID, inv.RoleID).Scan(&membershipID)
	if err != nil {
		return Membership{}, Session{}, fmt.Errorf("create membership: %w", err)
	}
	tag, err := tx.Exec(ctx, `UPDATE admin_invitations SET status='ACCEPTED',accepted_at=NOW() WHERE id=$1 AND status='PENDING' AND expires_at>NOW()`, inv.ID)
	if err != nil || tag.RowsAffected() != 1 {
		return Membership{}, Session{}, ErrConflict
	}
	var s Session
	err = tx.QueryRow(ctx, `INSERT INTO admin_sessions(membership_id,account_id,token_prefix,token_hash,status,challenge_id,auth_time,expires_at) VALUES($1,$2,$3,$4,'ACTIVE',$5,$6,$7) RETURNING id,membership_id,account_id,token_prefix,status,challenge_id,auth_time,expires_at,last_seen_at,created_at,revoked_at`, membershipID, account, prefix, hash, challengeID, authTime, exp).
		Scan(&s.ID, &s.MembershipID, &s.AccountID, &s.TokenPrefix, &s.Status, &s.ChallengeID, &s.AuthTime, &s.ExpiresAt, &s.LastSeenAt, &s.CreatedAt, &s.RevokedAt)
	if err != nil {
		return Membership{}, Session{}, err
	}
	if err = tx.Commit(ctx); err != nil {
		return Membership{}, Session{}, err
	}
	m, err := r.GetMembership(ctx, membershipID)
	return m, s, err
}

func (r *Repository) CreateSession(ctx context.Context, m Membership, challengeID string, authTime time.Time, prefix string, hash []byte, exp time.Time) (Session, error) {
	var s Session
	err := r.db.QueryRow(ctx, `INSERT INTO admin_sessions(membership_id,account_id,token_prefix,token_hash,status,challenge_id,auth_time,expires_at) VALUES($1,$2,$3,$4,'ACTIVE',$5,$6,$7) RETURNING id,membership_id,account_id,token_prefix,status,challenge_id,auth_time,expires_at,last_seen_at,created_at,revoked_at`, m.ID, m.AccountID, prefix, hash, challengeID, authTime, exp).
		Scan(&s.ID, &s.MembershipID, &s.AccountID, &s.TokenPrefix, &s.Status, &s.ChallengeID, &s.AuthTime, &s.ExpiresAt, &s.LastSeenAt, &s.CreatedAt, &s.RevokedAt)
	return s, err
}

func (r *Repository) AuthenticateSession(ctx context.Context, hash []byte) (Principal, error) {
	var p Principal
	var auth, exp time.Time
	err := r.db.QueryRow(ctx, `
SELECT s.id,a.id,m.id,a.email,COALESCE(a.display_name,''),m.tenant_id,m.application_id,r.role_key,r.name,r.permissions,s.auth_time,s.expires_at
FROM admin_sessions s JOIN admin_memberships m ON m.id=s.membership_id JOIN admin_accounts a ON a.id=s.account_id JOIN admin_roles r ON r.id=m.role_id
WHERE s.token_hash=$1 AND s.status='ACTIVE' AND s.expires_at>NOW() AND m.status='ACTIVE' AND (m.expires_at IS NULL OR m.expires_at>NOW()) AND a.status='ACTIVE'`, hash).
		Scan(&p.SessionID, &p.AccountID, &p.MembershipID, &p.Email, &p.DisplayName, &p.TenantID, &p.ApplicationID, &p.RoleKey, &p.RoleName, &p.Permissions, &auth, &exp)
	if errors.Is(err, pgx.ErrNoRows) {
		return Principal{}, ErrNotFound
	}
	if err != nil {
		return Principal{}, err
	}
	p.AuthTime = &auth
	p.ExpiresAt = &exp
	_, _ = r.db.Exec(ctx, `UPDATE admin_sessions SET last_seen_at=NOW() WHERE id=$1`, p.SessionID)
	return p, nil
}

func (r *Repository) ListSessions(ctx context.Context, tenant string, app *string) ([]Session, error) {
	rows, err := r.db.Query(ctx, `SELECT s.id,s.membership_id,s.account_id,s.token_prefix,s.status,s.challenge_id,s.auth_time,s.expires_at,s.last_seen_at,s.created_at,s.revoked_at FROM admin_sessions s JOIN admin_memberships m ON m.id=s.membership_id WHERE m.tenant_id=$1 AND ($2::uuid IS NULL OR m.application_id=$2::uuid) ORDER BY s.created_at DESC LIMIT 500`, tenant, app)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []Session{}
	for rows.Next() {
		var s Session
		if err := rows.Scan(&s.ID, &s.MembershipID, &s.AccountID, &s.TokenPrefix, &s.Status, &s.ChallengeID, &s.AuthTime, &s.ExpiresAt, &s.LastSeenAt, &s.CreatedAt, &s.RevokedAt); err != nil {
			return nil, err
		}
		out = append(out, s)
	}
	return out, rows.Err()
}

func (r *Repository) RevokeSession(ctx context.Context, id, tenant string) error {
	tag, err := r.db.Exec(ctx, `UPDATE admin_sessions s SET status='REVOKED',revoked_at=NOW() FROM admin_memberships m WHERE s.id=$1 AND s.membership_id=m.id AND m.tenant_id=$2 AND s.status='ACTIVE'`, id, tenant)
	if err != nil {
		return err
	}
	if tag.RowsAffected() != 1 {
		return ErrNotFound
	}
	return nil
}

func (r *Repository) RevokeMembership(ctx context.Context, id, tenant string) error {
	tx, err := r.db.Begin(ctx)
	if err != nil {
		return err
	}
	defer func() { _ = tx.Rollback(ctx) }()
	tag, err := tx.Exec(ctx, `UPDATE admin_memberships SET status='REVOKED',revoked_at=NOW(),updated_at=NOW() WHERE id=$1 AND tenant_id=$2 AND status='ACTIVE'`, id, tenant)
	if err != nil {
		return err
	}
	if tag.RowsAffected() != 1 {
		return ErrNotFound
	}
	if _, err = tx.Exec(ctx, `UPDATE admin_sessions SET status='REVOKED',revoked_at=NOW() WHERE membership_id=$1 AND status='ACTIVE'`, id); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

func (r *Repository) CreatePrivilegedAction(ctx context.Context, p Principal, method, path string, payloadHash []byte, reason string, app *string, exp time.Time) (PrivilegedAction, error) {
	var x PrivilegedAction
	err := r.db.QueryRow(ctx, `INSERT INTO admin_privileged_actions(membership_id,tenant_id,application_id,method,path,payload_sha256,reason,status,expires_at) VALUES($1,$2,$3,$4,$5,$6,$7,'PENDING',$8) RETURNING id,membership_id,tenant_id,application_id,method,path,encode(payload_sha256,'hex'),reason,status,expires_at,approved_by_membership_id,approved_by_root,created_at,approved_at,denied_at,consumed_at`, p.MembershipID, p.TenantID, app, method, path, payloadHash, reason, exp).
		Scan(&x.ID, &x.MembershipID, &x.TenantID, &x.ApplicationID, &x.Method, &x.Path, &x.PayloadSHA256, &x.Reason, &x.Status, &x.ExpiresAt, &x.ApprovedByMembershipID, &x.ApprovedByRoot, &x.CreatedAt, &x.ApprovedAt, &x.DeniedAt, &x.ConsumedAt)
	return x, err
}

func (r *Repository) ListPrivilegedActions(ctx context.Context, tenant string) ([]PrivilegedAction, error) {
	rows, err := r.db.Query(ctx, `SELECT id,membership_id,tenant_id,application_id,method,path,encode(payload_sha256,'hex'),reason,status,expires_at,approved_by_membership_id,approved_by_root,created_at,approved_at,denied_at,consumed_at FROM admin_privileged_actions WHERE tenant_id=$1 ORDER BY created_at DESC LIMIT 500`, tenant)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []PrivilegedAction{}
	for rows.Next() {
		var x PrivilegedAction
		if err := rows.Scan(&x.ID, &x.MembershipID, &x.TenantID, &x.ApplicationID, &x.Method, &x.Path, &x.PayloadSHA256, &x.Reason, &x.Status, &x.ExpiresAt, &x.ApprovedByMembershipID, &x.ApprovedByRoot, &x.CreatedAt, &x.ApprovedAt, &x.DeniedAt, &x.ConsumedAt); err != nil {
			return nil, err
		}
		out = append(out, x)
	}
	return out, rows.Err()
}

func (r *Repository) GetPrivilegedAction(ctx context.Context, id string) (PrivilegedAction, error) {
	var x PrivilegedAction
	err := r.db.QueryRow(ctx, `SELECT id,membership_id,tenant_id,application_id,method,path,encode(payload_sha256,'hex'),reason,status,expires_at,approved_by_membership_id,approved_by_root,created_at,approved_at,denied_at,consumed_at FROM admin_privileged_actions WHERE id=$1`, id).
		Scan(&x.ID, &x.MembershipID, &x.TenantID, &x.ApplicationID, &x.Method, &x.Path, &x.PayloadSHA256, &x.Reason, &x.Status, &x.ExpiresAt, &x.ApprovedByMembershipID, &x.ApprovedByRoot, &x.CreatedAt, &x.ApprovedAt, &x.DeniedAt, &x.ConsumedAt)
	if errors.Is(err, pgx.ErrNoRows) {
		return PrivilegedAction{}, ErrNotFound
	}
	return x, err
}

func (r *Repository) DecidePrivilegedAction(ctx context.Context, id string, p Principal, approve bool) (PrivilegedAction, error) {
	x, err := r.GetPrivilegedAction(ctx, id)
	if err != nil {
		return x, err
	}
	if x.TenantID != p.TenantID && !p.Root {
		return x, ErrNotFound
	}
	if !p.Root && x.MembershipID == p.MembershipID {
		return x, fmt.Errorf("%w: requester cannot approve own action", ErrConflict)
	}
	status := "DENIED"
	var approver *string
	root := false
	if approve {
		status = "APPROVED"
		root = p.Root
		if !p.Root {
			v := p.MembershipID
			approver = &v
		}
	}
	tag, err := r.db.Exec(ctx, `UPDATE admin_privileged_actions SET status=$2::VARCHAR,approved_by_membership_id=$3,approved_by_root=$4,approved_at=CASE WHEN $2::VARCHAR='APPROVED' THEN NOW() ELSE NULL END,denied_at=CASE WHEN $2::VARCHAR='DENIED' THEN NOW() ELSE NULL END WHERE id=$1 AND status='PENDING' AND expires_at>NOW()`, id, status, approver, root)
	if err != nil {
		return x, err
	}
	if tag.RowsAffected() != 1 {
		return x, ErrConflict
	}
	return r.GetPrivilegedAction(ctx, id)
}

func (r *Repository) ConsumePrivilegedAction(ctx context.Context, id, membership, method, path string, payloadHash []byte) error {
	tag, err := r.db.Exec(ctx, `UPDATE admin_privileged_actions SET status='CONSUMED',consumed_at=NOW() WHERE id=$1 AND membership_id=$2 AND status='APPROVED' AND expires_at>NOW() AND method=$3 AND path=$4 AND payload_sha256=$5`, id, membership, method, path, payloadHash)
	if err != nil {
		return err
	}
	if tag.RowsAffected() != 1 {
		return ErrNotFound
	}
	return nil
}

func (r *Repository) ApplicationTenant(ctx context.Context, app string) (string, error) {
	var t string
	err := r.db.QueryRow(ctx, `SELECT tenant_id FROM applications WHERE id=$1`, app).Scan(&t)
	if errors.Is(err, pgx.ErrNoRows) {
		return "", ErrNotFound
	}
	return t, err
}
func (r *Repository) APIKeyScope(ctx context.Context, id string) (string, string, error) {
	var t, a string
	err := r.db.QueryRow(ctx, `SELECT tenant_id,application_id FROM application_api_keys WHERE id=$1`, id).Scan(&t, &a)
	if errors.Is(err, pgx.ErrNoRows) {
		return "", "", ErrNotFound
	}
	return t, a, err
}
func (r *Repository) EventScope(ctx context.Context, table, id string) (string, *string, error) {
	if table != "audit_logs" && table != "security_events" {
		return "", nil, fmt.Errorf("unsupported table")
	}
	var t *string
	var a *string
	err := r.db.QueryRow(ctx, `SELECT tenant_id,application_id FROM `+table+` WHERE id=$1`, id).Scan(&t, &a)
	if errors.Is(err, pgx.ErrNoRows) {
		return "", nil, ErrNotFound
	}
	if err != nil {
		return "", nil, err
	}
	if t == nil {
		return "", a, nil
	}
	return *t, a, nil
}
func (r *Repository) SSOSessionScope(ctx context.Context, id string) (string, string, error) {
	var t, a string
	err := r.db.QueryRow(ctx, `SELECT tenant_id,application_id FROM browser_sso_sessions WHERE id=$1`, id).Scan(&t, &a)
	if errors.Is(err, pgx.ErrNoRows) {
		return "", "", ErrNotFound
	}
	return t, a, err
}
