package passkey

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"

	"github.com/go-webauthn/webauthn/webauthn"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/pracsphere/prac2fa/internal/secretvault"
)

var (
	ErrNotFound      = errors.New("passkey not found")
	ErrAlreadyExists = errors.New("passkey credential already exists")
	ErrInvalidState  = errors.New("passkey is in an invalid state")
)

type Repository struct {
	db    *pgxpool.Pool
	vault *secretvault.Protector
}

func NewRepository(
	db *pgxpool.Pool,
	vault *secretvault.Protector,
) *Repository {
	return &Repository{
		db:    db,
		vault: vault,
	}
}

func (r *Repository) LoadUser(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
) (User, error) {
	var user User
	var status string

	err := r.db.QueryRow(
		ctx,
		`
SELECT
id,
tenant_id,
application_id,
external_user_id,
COALESCE(email, ''),
COALESCE(display_name, ''),
status
FROM identities
WHERE id = $1
  AND tenant_id = $2
  AND application_id = $3
`,
		identityID,
		tenantID,
		applicationID,
	).Scan(
		&user.IdentityID,
		&user.TenantID,
		&user.ApplicationID,
		&user.ExternalUserID,
		&user.Email,
		&user.DisplayName,
		&status,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return User{}, ErrNotFound
	}
	if err != nil {
		return User{}, fmt.Errorf("load passkey user: %w", err)
	}
	if status != "ACTIVE" {
		return User{}, ErrInvalidState
	}

	rows, err := r.db.Query(
		ctx,
		`
SELECT
pc.factor_id,
pc.encrypted_credential,
pc.encryption_nonce,
pc.credential_envelope
FROM passkey_credentials pc
JOIN factors f ON f.id = pc.factor_id
WHERE pc.identity_id = $1
  AND pc.tenant_id = $2
  AND pc.application_id = $3
  AND pc.revoked_at IS NULL
  AND f.status = 'ACTIVE'
  AND f.factor_type = 'PASSKEY'
ORDER BY pc.created_at ASC
`,
		identityID,
		tenantID,
		applicationID,
	)
	if err != nil {
		return User{}, fmt.Errorf("list passkey credentials: %w", err)
	}
	defer rows.Close()

	user.Credentials = make([]webauthn.Credential, 0)

	for rows.Next() {
		var factorID string
		var ciphertext []byte
		var nonce []byte
		var envelope []byte

		if err := rows.Scan(
			&factorID,
			&ciphertext,
			&nonce,
			&envelope,
		); err != nil {
			return User{}, fmt.Errorf("scan passkey credential: %w", err)
		}

		plaintext, err := r.vault.Decrypt(
			ctx,
			ciphertext,
			nonce,
			envelope,
			passkeyAAD(factorID, identityID),
		)
		if err != nil {
			return User{}, fmt.Errorf("decrypt passkey credential: %w", err)
		}

		var credential webauthn.Credential
		if err := json.Unmarshal(plaintext, &credential); err != nil {
			return User{}, fmt.Errorf("decode passkey credential: %w", err)
		}

		user.Credentials = append(user.Credentials, credential)
	}

	if err := rows.Err(); err != nil {
		return User{}, fmt.Errorf("iterate passkey credentials: %w", err)
	}

	return user, nil
}

func (r *Repository) Create(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
	factorID string,
	label string,
	rpID string,
	credential *webauthn.Credential,
) (CredentialView, error) {
	encoded, err := json.Marshal(credential)
	if err != nil {
		return CredentialView{}, fmt.Errorf("encode passkey credential: %w", err)
	}

	protected, err := r.vault.Protect(
		ctx,
		encoded,
		passkeyAAD(factorID, identityID),
	)
	if err != nil {
		return CredentialView{}, fmt.Errorf("encrypt passkey credential: %w", err)
	}

	tx, err := r.db.Begin(ctx)
	if err != nil {
		return CredentialView{}, fmt.Errorf("begin passkey create: %w", err)
	}
	defer func() {
		_ = tx.Rollback(ctx)
	}()

	var active bool
	err = tx.QueryRow(
		ctx,
		`
SELECT EXISTS (
SELECT 1
FROM identities
WHERE id = $1
  AND tenant_id = $2
  AND application_id = $3
  AND status = 'ACTIVE'
)
`,
		identityID,
		tenantID,
		applicationID,
	).Scan(&active)
	if err != nil {
		return CredentialView{}, fmt.Errorf("check passkey identity: %w", err)
	}
	if !active {
		return CredentialView{}, ErrInvalidState
	}

	_, err = tx.Exec(
		ctx,
		`
INSERT INTO factors (
id,
identity_id,
factor_type,
label,
status
)
VALUES ($1, $2, 'PASSKEY', NULLIF($3, ''), 'ACTIVE')
`,
		factorID,
		identityID,
		label,
	)
	if err != nil {
		return CredentialView{}, fmt.Errorf("insert passkey factor: %w", err)
	}

	_, err = tx.Exec(
		ctx,
		`
INSERT INTO passkey_credentials (
factor_id,
tenant_id,
application_id,
identity_id,
credential_id,
encrypted_credential,
encryption_nonce,
credential_envelope,
envelope_provider,
envelope_key_id,
envelope_migrated_at,
secret_version,
rp_id,
sign_count,
backup_eligible,
backup_state
)
VALUES (
$1, $2, $3, $4, $5, $6, $7, $8,
NULLIF($9, ''), NULLIF($10, ''),
CASE WHEN $8::BYTEA IS NULL THEN NULL ELSE NOW() END,
1, $11, $12, $13, $14
)
`,
		factorID,
		tenantID,
		applicationID,
		identityID,
		credential.ID,
		protected.LegacyCiphertext,
		protected.LegacyNonce,
		protected.Envelope,
		protected.EnvelopeProvider,
		protected.EnvelopeKeyID,
		rpID,
		credential.Authenticator.SignCount,
		credential.Flags.BackupEligible,
		credential.Flags.BackupState,
	)
	if err != nil {
		if isUniqueViolation(err) {
			return CredentialView{}, ErrAlreadyExists
		}
		return CredentialView{}, fmt.Errorf("insert passkey credential: %w", err)
	}

	if err := tx.Commit(ctx); err != nil {
		return CredentialView{}, fmt.Errorf("commit passkey create: %w", err)
	}

	return r.Get(ctx, tenantID, applicationID, factorID)
}

func (r *Repository) UpdateAfterAuthentication(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
	credential *webauthn.Credential,
) (CredentialView, error) {
	var factorID string

	err := r.db.QueryRow(
		ctx,
		`
SELECT factor_id
FROM passkey_credentials
WHERE credential_id = $1
  AND tenant_id = $2
  AND application_id = $3
  AND identity_id = $4
  AND revoked_at IS NULL
`,
		credential.ID,
		tenantID,
		applicationID,
		identityID,
	).Scan(&factorID)
	if errors.Is(err, pgx.ErrNoRows) {
		return CredentialView{}, ErrNotFound
	}
	if err != nil {
		return CredentialView{}, fmt.Errorf("locate authenticated passkey: %w", err)
	}

	encoded, err := json.Marshal(credential)
	if err != nil {
		return CredentialView{}, fmt.Errorf("encode authenticated passkey: %w", err)
	}

	protected, err := r.vault.Protect(
		ctx,
		encoded,
		passkeyAAD(factorID, identityID),
	)
	if err != nil {
		return CredentialView{}, fmt.Errorf("encrypt authenticated passkey: %w", err)
	}

	tag, err := r.db.Exec(
		ctx,
		`
UPDATE passkey_credentials
SET encrypted_credential = $5,
    encryption_nonce = $6,
    credential_envelope = $7,
    envelope_provider = NULLIF($8, ''),
    envelope_key_id = NULLIF($9, ''),
    envelope_migrated_at = CASE
        WHEN $7::BYTEA IS NULL THEN envelope_migrated_at
        ELSE NOW()
    END,
    sign_count = $10,
    backup_eligible = $11,
    backup_state = $12,
    last_used_at = NOW(),
    updated_at = NOW()
WHERE factor_id = $1
  AND tenant_id = $2
  AND application_id = $3
  AND identity_id = $4
  AND revoked_at IS NULL
`,
		factorID,
		tenantID,
		applicationID,
		identityID,
		protected.LegacyCiphertext,
		protected.LegacyNonce,
		protected.Envelope,
		protected.EnvelopeProvider,
		protected.EnvelopeKeyID,
		credential.Authenticator.SignCount,
		credential.Flags.BackupEligible,
		credential.Flags.BackupState,
	)
	if err != nil {
		return CredentialView{}, fmt.Errorf("update authenticated passkey: %w", err)
	}
	if tag.RowsAffected() != 1 {
		return CredentialView{}, ErrNotFound
	}

	return r.Get(ctx, tenantID, applicationID, factorID)
}

func (r *Repository) Get(
	ctx context.Context,
	tenantID string,
	applicationID string,
	factorID string,
) (CredentialView, error) {
	var item CredentialView
	var credentialID []byte

	err := r.db.QueryRow(
		ctx,
		`
SELECT
pc.factor_id,
pc.identity_id,
COALESCE(f.label, ''),
f.status,
pc.credential_id,
pc.rp_id,
pc.sign_count,
pc.backup_eligible,
pc.backup_state,
pc.last_used_at,
pc.revoked_at,
pc.created_at,
pc.updated_at
FROM passkey_credentials pc
JOIN factors f ON f.id = pc.factor_id
JOIN identities i ON i.id = pc.identity_id
WHERE pc.factor_id = $1
  AND pc.tenant_id = $2
  AND pc.application_id = $3
  AND i.tenant_id = $2
  AND i.application_id = $3
`,
		factorID,
		tenantID,
		applicationID,
	).Scan(
		&item.FactorID,
		&item.IdentityID,
		&item.Label,
		&item.Status,
		&credentialID,
		&item.RPID,
		&item.SignCount,
		&item.BackupEligible,
		&item.BackupState,
		&item.LastUsedAt,
		&item.RevokedAt,
		&item.CreatedAt,
		&item.UpdatedAt,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return CredentialView{}, ErrNotFound
	}
	if err != nil {
		return CredentialView{}, fmt.Errorf("get passkey: %w", err)
	}

	item.CredentialID = base64.RawURLEncoding.EncodeToString(credentialID)

	return item, nil
}

func (r *Repository) List(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
) ([]CredentialView, error) {
	rows, err := r.db.Query(
		ctx,
		`
SELECT
pc.factor_id,
pc.identity_id,
COALESCE(f.label, ''),
f.status,
pc.credential_id,
pc.rp_id,
pc.sign_count,
pc.backup_eligible,
pc.backup_state,
pc.last_used_at,
pc.revoked_at,
pc.created_at,
pc.updated_at
FROM passkey_credentials pc
JOIN factors f ON f.id = pc.factor_id
JOIN identities i ON i.id = pc.identity_id
WHERE pc.identity_id = $1
  AND pc.tenant_id = $2
  AND pc.application_id = $3
  AND i.tenant_id = $2
  AND i.application_id = $3
ORDER BY pc.created_at DESC
`,
		identityID,
		tenantID,
		applicationID,
	)
	if err != nil {
		return nil, fmt.Errorf("list passkeys: %w", err)
	}
	defer rows.Close()

	items := make([]CredentialView, 0)

	for rows.Next() {
		var item CredentialView
		var credentialID []byte

		if err := rows.Scan(
			&item.FactorID,
			&item.IdentityID,
			&item.Label,
			&item.Status,
			&credentialID,
			&item.RPID,
			&item.SignCount,
			&item.BackupEligible,
			&item.BackupState,
			&item.LastUsedAt,
			&item.RevokedAt,
			&item.CreatedAt,
			&item.UpdatedAt,
		); err != nil {
			return nil, fmt.Errorf("scan passkey: %w", err)
		}

		item.CredentialID = base64.RawURLEncoding.EncodeToString(credentialID)
		items = append(items, item)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("iterate passkeys: %w", err)
	}

	return items, nil
}

func (r *Repository) Revoke(
	ctx context.Context,
	tenantID string,
	applicationID string,
	factorID string,
) (CredentialView, error) {
	tx, err := r.db.Begin(ctx)
	if err != nil {
		return CredentialView{}, fmt.Errorf("begin passkey revoke: %w", err)
	}
	defer func() {
		_ = tx.Rollback(ctx)
	}()

	tag, err := tx.Exec(
		ctx,
		`
UPDATE passkey_credentials
SET revoked_at = COALESCE(revoked_at, NOW()),
    updated_at = NOW()
WHERE factor_id = $1
  AND tenant_id = $2
  AND application_id = $3
  AND revoked_at IS NULL
`,
		factorID,
		tenantID,
		applicationID,
	)
	if err != nil {
		return CredentialView{}, fmt.Errorf("revoke passkey credential: %w", err)
	}
	if tag.RowsAffected() != 1 {
		return CredentialView{}, ErrNotFound
	}

	_, err = tx.Exec(
		ctx,
		`
UPDATE factors f
SET status = 'DISABLED',
    updated_at = NOW()
FROM identities i
WHERE f.id = $1
  AND i.id = f.identity_id
  AND i.tenant_id = $2
  AND i.application_id = $3
  AND f.factor_type = 'PASSKEY'
`,
		factorID,
		tenantID,
		applicationID,
	)
	if err != nil {
		return CredentialView{}, fmt.Errorf("revoke passkey factor: %w", err)
	}

	if err := tx.Commit(ctx); err != nil {
		return CredentialView{}, fmt.Errorf("commit passkey revoke: %w", err)
	}

	return r.Get(ctx, tenantID, applicationID, factorID)
}

func passkeyAAD(factorID string, identityID string) []byte {
	return []byte("prac2fa:passkey:v1:" + factorID + ":" + identityID)
}

func isUniqueViolation(err error) bool {
	var pgErr interface {
		SQLState() string
	}

	if errors.As(err, &pgErr) {
		return pgErr.SQLState() == "23505"
	}

	return false
}
