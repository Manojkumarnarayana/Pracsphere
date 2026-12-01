package transactionauth

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/pracsphere/prac2fa/internal/secretvault"
)

var ErrNotFound = errors.New("transaction authorization resource not found")

type Repository struct {
	db    *pgxpool.Pool
	vault *secretvault.Protector
}

func NewRepository(db *pgxpool.Pool, vault *secretvault.Protector) *Repository {
	return &Repository{db: db, vault: vault}
}

func signingKeyAAD(applicationID, keyID string) []byte {
	return []byte("prac2fa:transaction-signing-key:v1:" + applicationID + ":" + keyID)
}

func (r *Repository) GetAssurance(
	ctx context.Context,
	tenantID, applicationID, identityID string,
) (IdentityAssurance, error) {
	var item IdentityAssurance
	var attrs []string
	err := r.db.QueryRow(
		ctx,
		`
		SELECT
			tenant_id, application_id, identity_id, assurance_level,
			COALESCE(source,''), COALESCE(verified_attributes, ARRAY[]::text[]),
			COALESCE(evidence_reference_hash,''), verified_at, expires_at, updated_at
		FROM identity_assurance_profiles
		WHERE tenant_id=$1 AND application_id=$2 AND identity_id=$3
		`,
		tenantID, applicationID, identityID,
	).Scan(
		&item.TenantID,
		&item.ApplicationID,
		&item.IdentityID,
		&item.Level,
		&item.Source,
		&attrs,
		&item.EvidenceReferenceHash,
		&item.VerifiedAt,
		&item.ExpiresAt,
		&item.UpdatedAt,
	)
	if errors.Is(err, pgx.ErrNoRows) {
		return IdentityAssurance{
			TenantID:           tenantID,
			ApplicationID:      applicationID,
			IdentityID:         identityID,
			Level:              AssuranceUnverified,
			VerifiedAttributes: []string{},
		}, nil
	}
	if err != nil {
		return IdentityAssurance{}, fmt.Errorf("get identity assurance: %w", err)
	}
	item.VerifiedAttributes = attrs
	if item.ExpiresAt != nil && time.Now().UTC().After(*item.ExpiresAt) {
		item.Level = AssuranceUnverified
	}
	return item, nil
}

func (r *Repository) UpsertAssurance(
	ctx context.Context,
	tenantID, applicationID, identityID string,
	input UpsertAssuranceInput,
) (IdentityAssurance, error) {
	var verifiedAt *time.Time
	if input.Level != AssuranceUnverified {
		now := time.Now().UTC()
		verifiedAt = &now
	}
	evidenceHash := EvidenceHash(input.EvidenceReference)

	var item IdentityAssurance
	var attrs []string
	err := r.db.QueryRow(
		ctx,
		`
		INSERT INTO identity_assurance_profiles (
			tenant_id, application_id, identity_id, assurance_level,
			source, verified_attributes, evidence_reference_hash,
			verified_at, expires_at, updated_at
		)
		VALUES ($1,$2,$3,$4,NULLIF($5,''),$6,NULLIF($7,''),$8,$9,NOW())
		ON CONFLICT (tenant_id, application_id, identity_id)
		DO UPDATE SET
			assurance_level=EXCLUDED.assurance_level,
			source=EXCLUDED.source,
			verified_attributes=EXCLUDED.verified_attributes,
			evidence_reference_hash=EXCLUDED.evidence_reference_hash,
			verified_at=EXCLUDED.verified_at,
			expires_at=EXCLUDED.expires_at,
			updated_at=NOW()
		RETURNING
			tenant_id, application_id, identity_id, assurance_level,
			COALESCE(source,''), COALESCE(verified_attributes, ARRAY[]::text[]),
			COALESCE(evidence_reference_hash,''), verified_at, expires_at, updated_at
		`,
		tenantID,
		applicationID,
		identityID,
		input.Level,
		input.Source,
		input.VerifiedAttributes,
		evidenceHash,
		verifiedAt,
		input.ExpiresAt,
	).Scan(
		&item.TenantID,
		&item.ApplicationID,
		&item.IdentityID,
		&item.Level,
		&item.Source,
		&attrs,
		&item.EvidenceReferenceHash,
		&item.VerifiedAt,
		&item.ExpiresAt,
		&item.UpdatedAt,
	)
	if err != nil {
		return IdentityAssurance{}, fmt.Errorf("upsert identity assurance: %w", err)
	}
	item.VerifiedAttributes = attrs
	return item, nil
}

func (r *Repository) GetPolicy(
	ctx context.Context,
	tenantID, applicationID string,
) (Policy, error) {
	_, err := r.db.Exec(
		ctx,
		`
		INSERT INTO transaction_signing_policies (
			tenant_id, application_id
		)
		VALUES ($1,$2)
		ON CONFLICT (tenant_id, application_id) DO NOTHING
		`,
		tenantID, applicationID,
	)
	if err != nil {
		return Policy{}, fmt.Errorf("ensure transaction signing policy: %w", err)
	}

	var item Policy
	err = r.db.QueryRow(
		ctx,
		`
		SELECT
			tenant_id, application_id, enabled, minimum_identity_assurance,
			default_required_strength, payment_required_strength,
			admin_required_strength, document_required_strength,
			allow_recovery, transaction_ttl_seconds, assertion_ttl_seconds,
			version, updated_at
		FROM transaction_signing_policies
		WHERE tenant_id=$1 AND application_id=$2
		`,
		tenantID, applicationID,
	).Scan(
		&item.TenantID,
		&item.ApplicationID,
		&item.Enabled,
		&item.MinimumIdentityAssurance,
		&item.DefaultRequiredStrength,
		&item.PaymentRequiredStrength,
		&item.AdminRequiredStrength,
		&item.DocumentRequiredStrength,
		&item.AllowRecovery,
		&item.TransactionTTLSeconds,
		&item.AssertionTTLSeconds,
		&item.Version,
		&item.UpdatedAt,
	)
	if err != nil {
		return Policy{}, fmt.Errorf("get transaction signing policy: %w", err)
	}
	return item, nil
}

func (r *Repository) UpdatePolicy(
	ctx context.Context,
	tenantID, applicationID string,
	input UpdatePolicyInput,
) (Policy, error) {
	_, err := r.GetPolicy(ctx, tenantID, applicationID)
	if err != nil {
		return Policy{}, err
	}

	var item Policy
	err = r.db.QueryRow(
		ctx,
		`
		UPDATE transaction_signing_policies
		SET
			enabled=$3,
			minimum_identity_assurance=$4,
			default_required_strength=$5,
			payment_required_strength=$6,
			admin_required_strength=$7,
			document_required_strength=$8,
			allow_recovery=$9,
			transaction_ttl_seconds=$10,
			assertion_ttl_seconds=$11,
			version=version+1,
			updated_at=NOW()
		WHERE tenant_id=$1 AND application_id=$2
		RETURNING
			tenant_id, application_id, enabled, minimum_identity_assurance,
			default_required_strength, payment_required_strength,
			admin_required_strength, document_required_strength,
			allow_recovery, transaction_ttl_seconds, assertion_ttl_seconds,
			version, updated_at
		`,
		tenantID,
		applicationID,
		input.Enabled,
		input.MinimumIdentityAssurance,
		input.DefaultRequiredStrength,
		input.PaymentRequiredStrength,
		input.AdminRequiredStrength,
		input.DocumentRequiredStrength,
		input.AllowRecovery,
		input.TransactionTTLSeconds,
		input.AssertionTTLSeconds,
	).Scan(
		&item.TenantID,
		&item.ApplicationID,
		&item.Enabled,
		&item.MinimumIdentityAssurance,
		&item.DefaultRequiredStrength,
		&item.PaymentRequiredStrength,
		&item.AdminRequiredStrength,
		&item.DocumentRequiredStrength,
		&item.AllowRecovery,
		&item.TransactionTTLSeconds,
		&item.AssertionTTLSeconds,
		&item.Version,
		&item.UpdatedAt,
	)
	if err != nil {
		return Policy{}, fmt.Errorf("update transaction signing policy: %w", err)
	}
	return item, nil
}

func (r *Repository) CreateTransaction(
	ctx context.Context,
	item Transaction,
) (Transaction, error) {
	payloadJSON, err := json.Marshal(item.Payload)
	if err != nil {
		return Transaction{}, fmt.Errorf("marshal transaction payload: %w", err)
	}
	displayJSON, err := json.Marshal(item.Display)
	if err != nil {
		return Transaction{}, fmt.Errorf("marshal transaction display: %w", err)
	}

	var payloadRaw, displayRaw []byte
	err = r.db.QueryRow(
		ctx,
		`
		INSERT INTO step_up_transactions (
			id, tenant_id, application_id, identity_id, external_user_id,
			transaction_type, status, required_strength, identity_assurance,
			payload, display, digest_sha256, expires_at
		)
		VALUES (
			$1,$2,$3,$4,NULLIF($5,''),
			$6,$7,$8,$9,
			$10::jsonb,$11::jsonb,$12,$13
		)
		RETURNING
			id, tenant_id, application_id, identity_id,
			COALESCE(external_user_id,''), transaction_type, status,
			required_strength, identity_assurance, payload, display,
			digest_sha256, challenge_id, COALESCE(challenge_method,''),
			COALESCE(assertion,''), COALESCE(assertion_key_id,''),
			expires_at, approved_at, cancelled_at, created_at, updated_at
		`,
		item.ID,
		item.TenantID,
		item.ApplicationID,
		item.IdentityID,
		item.ExternalUserID,
		item.Type,
		item.Status,
		item.RequiredStrength,
		item.AssuranceLevel,
		payloadJSON,
		displayJSON,
		item.Digest,
		item.ExpiresAt,
	).Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.IdentityID,
		&item.ExternalUserID,
		&item.Type,
		&item.Status,
		&item.RequiredStrength,
		&item.AssuranceLevel,
		&payloadRaw,
		&displayRaw,
		&item.Digest,
		&item.ChallengeID,
		&item.ChallengeMethod,
		&item.Assertion,
		&item.AssertionKeyID,
		&item.ExpiresAt,
		&item.ApprovedAt,
		&item.CancelledAt,
		&item.CreatedAt,
		&item.UpdatedAt,
	)
	if err != nil {
		return Transaction{}, fmt.Errorf("create step-up transaction: %w", err)
	}
	if err := json.Unmarshal(payloadRaw, &item.Payload); err != nil {
		return Transaction{}, err
	}
	if err := json.Unmarshal(displayRaw, &item.Display); err != nil {
		return Transaction{}, err
	}
	return item, nil
}

func (r *Repository) GetTransaction(
	ctx context.Context,
	tenantID, applicationID, transactionID string,
) (Transaction, error) {
	return r.getTransaction(ctx, `
		WHERE id=$1 AND tenant_id=$2 AND application_id=$3
	`, transactionID, tenantID, applicationID)
}

func (r *Repository) getTransaction(
	ctx context.Context,
	where string,
	args ...any,
) (Transaction, error) {
	var item Transaction
	var payloadRaw, displayRaw []byte
	query := `
		SELECT
			id, tenant_id, application_id, identity_id,
			COALESCE(external_user_id,''), transaction_type, status,
			required_strength, identity_assurance, payload, display,
			digest_sha256, challenge_id, COALESCE(challenge_method,''),
			COALESCE(assertion,''), COALESCE(assertion_key_id,''),
			expires_at, approved_at, cancelled_at, created_at, updated_at
		FROM step_up_transactions
	` + where
	err := r.db.QueryRow(ctx, query, args...).Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.IdentityID,
		&item.ExternalUserID,
		&item.Type,
		&item.Status,
		&item.RequiredStrength,
		&item.AssuranceLevel,
		&payloadRaw,
		&displayRaw,
		&item.Digest,
		&item.ChallengeID,
		&item.ChallengeMethod,
		&item.Assertion,
		&item.AssertionKeyID,
		&item.ExpiresAt,
		&item.ApprovedAt,
		&item.CancelledAt,
		&item.CreatedAt,
		&item.UpdatedAt,
	)
	if errors.Is(err, pgx.ErrNoRows) {
		return Transaction{}, ErrNotFound
	}
	if err != nil {
		return Transaction{}, fmt.Errorf("get step-up transaction: %w", err)
	}
	if err := json.Unmarshal(payloadRaw, &item.Payload); err != nil {
		return Transaction{}, err
	}
	if err := json.Unmarshal(displayRaw, &item.Display); err != nil {
		return Transaction{}, err
	}
	return item, nil
}

func (r *Repository) ListTransactions(
	ctx context.Context,
	tenantID, applicationID string,
	identityID string,
	limit int,
) ([]Transaction, error) {
	if limit < 1 || limit > 200 {
		limit = 50
	}
	args := []any{tenantID, applicationID, limit}
	where := `WHERE tenant_id=$1 AND application_id=$2`
	if strings.TrimSpace(identityID) != "" {
		where += ` AND identity_id=$4`
		args = append(args, identityID)
	}
	rows, err := r.db.Query(
		ctx,
		`
		SELECT
			id, tenant_id, application_id, identity_id,
			COALESCE(external_user_id,''), transaction_type, status,
			required_strength, identity_assurance, payload, display,
			digest_sha256, challenge_id, COALESCE(challenge_method,''),
			COALESCE(assertion,''), COALESCE(assertion_key_id,''),
			expires_at, approved_at, cancelled_at, created_at, updated_at
		FROM step_up_transactions
		`+where+`
		ORDER BY created_at DESC
		LIMIT $3
		`,
		args...,
	)
	if err != nil {
		return nil, fmt.Errorf("list step-up transactions: %w", err)
	}
	defer rows.Close()

	items := []Transaction{}
	for rows.Next() {
		var item Transaction
		var payloadRaw, displayRaw []byte
		if err := rows.Scan(
			&item.ID,
			&item.TenantID,
			&item.ApplicationID,
			&item.IdentityID,
			&item.ExternalUserID,
			&item.Type,
			&item.Status,
			&item.RequiredStrength,
			&item.AssuranceLevel,
			&payloadRaw,
			&displayRaw,
			&item.Digest,
			&item.ChallengeID,
			&item.ChallengeMethod,
			&item.Assertion,
			&item.AssertionKeyID,
			&item.ExpiresAt,
			&item.ApprovedAt,
			&item.CancelledAt,
			&item.CreatedAt,
			&item.UpdatedAt,
		); err != nil {
			return nil, fmt.Errorf("scan step-up transaction: %w", err)
		}
		_ = json.Unmarshal(payloadRaw, &item.Payload)
		_ = json.Unmarshal(displayRaw, &item.Display)
		items = append(items, item)
	}
	return items, rows.Err()
}

func (r *Repository) BindChallenge(
	ctx context.Context,
	item Transaction,
	challengeID, method string,
) (Transaction, error) {
	tag, err := r.db.Exec(
		ctx,
		`
		UPDATE step_up_transactions
		SET
			status='BOUND',
			challenge_id=$4,
			challenge_method=$5,
			updated_at=NOW()
		WHERE id=$1 AND tenant_id=$2 AND application_id=$3
		  AND status='PENDING'
		  AND expires_at > NOW()
		`,
		item.ID, item.TenantID, item.ApplicationID, challengeID, method,
	)
	if err != nil {
		return Transaction{}, fmt.Errorf("bind challenge to transaction: %w", err)
	}
	if tag.RowsAffected() != 1 {
		return Transaction{}, fmt.Errorf("transaction is no longer bindable")
	}
	return r.GetTransaction(ctx, item.TenantID, item.ApplicationID, item.ID)
}

func (r *Repository) Approve(
	ctx context.Context,
	item Transaction,
	assertion, keyID string,
) (Transaction, error) {
	tag, err := r.db.Exec(
		ctx,
		`
		UPDATE step_up_transactions
		SET
			status='APPROVED',
			assertion=$4,
			assertion_key_id=$5,
			approved_at=NOW(),
			updated_at=NOW()
		WHERE id=$1 AND tenant_id=$2 AND application_id=$3
		  AND status='BOUND'
		  AND expires_at > NOW()
		`,
		item.ID, item.TenantID, item.ApplicationID, assertion, keyID,
	)
	if err != nil {
		return Transaction{}, fmt.Errorf("approve transaction: %w", err)
	}
	if tag.RowsAffected() != 1 {
		return Transaction{}, fmt.Errorf("transaction is no longer approvable")
	}
	return r.GetTransaction(ctx, item.TenantID, item.ApplicationID, item.ID)
}

func (r *Repository) Cancel(
	ctx context.Context,
	tenantID, applicationID, transactionID string,
) (Transaction, error) {
	tag, err := r.db.Exec(
		ctx,
		`
		UPDATE step_up_transactions
		SET status='CANCELLED', cancelled_at=NOW(), updated_at=NOW()
		WHERE id=$1 AND tenant_id=$2 AND application_id=$3
		  AND status IN ('PENDING','BOUND')
		`,
		transactionID, tenantID, applicationID,
	)
	if err != nil {
		return Transaction{}, fmt.Errorf("cancel transaction: %w", err)
	}
	if tag.RowsAffected() == 0 {
		item, getErr := r.GetTransaction(ctx, tenantID, applicationID, transactionID)
		if getErr != nil {
			return Transaction{}, getErr
		}
		return item, nil
	}
	return r.GetTransaction(ctx, tenantID, applicationID, transactionID)
}

func (r *Repository) EnsureActiveSigningKey(
	ctx context.Context,
	tenantID, applicationID string,
) (SigningKey, ed25519.PrivateKey, error) {
	tx, err := r.db.Begin(ctx)
	if err != nil {
		return SigningKey{}, nil, err
	}
	defer tx.Rollback(ctx)

	if _, err := tx.Exec(ctx, `SELECT pg_advisory_xact_lock(hashtext($1))`,
		"prac2fa:txn-signing:"+applicationID); err != nil {
		return SigningKey{}, nil, err
	}

	var key SigningKey
	var legacyCiphertext, legacyNonce, envelope []byte
	err = tx.QueryRow(
		ctx,
		`
		SELECT
			id, tenant_id, application_id, key_id, status, public_key,
			COALESCE(private_key_ciphertext,''::bytea),
			COALESCE(private_key_nonce,''::bytea),
			COALESCE(private_key_envelope,''::bytea),
			created_at, retired_at
		FROM transaction_signing_keys
		WHERE tenant_id=$1 AND application_id=$2 AND status='ACTIVE'
		ORDER BY created_at DESC
		LIMIT 1
		FOR UPDATE
		`,
		tenantID, applicationID,
	).Scan(
		&key.ID, &key.TenantID, &key.ApplicationID, &key.KeyID,
		&key.Status, &key.PublicKey,
		&legacyCiphertext, &legacyNonce, &envelope,
		&key.CreatedAt, &key.RetiredAt,
	)
	if err == nil {
		if err := tx.Commit(ctx); err != nil {
			return SigningKey{}, nil, err
		}
		plain, err := r.vault.Decrypt(
			ctx, legacyCiphertext, legacyNonce, envelope,
			signingKeyAAD(applicationID, key.KeyID),
		)
		if err != nil {
			return SigningKey{}, nil, fmt.Errorf("decrypt transaction signing key: %w", err)
		}
		return key, ed25519.PrivateKey(plain), nil
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return SigningKey{}, nil, fmt.Errorf("find transaction signing key: %w", err)
	}

	publicKey, privateKey, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		return SigningKey{}, nil, fmt.Errorf("generate transaction signing key: %w", err)
	}
	key.ID = uuid.NewString()
	key.KeyID = "txn_" + strings.ReplaceAll(key.ID, "-", "")[:20]
	protected, err := r.vault.Protect(
		ctx,
		privateKey,
		signingKeyAAD(applicationID, key.KeyID),
	)
	if err != nil {
		return SigningKey{}, nil, fmt.Errorf("protect transaction signing key: %w", err)
	}

	err = tx.QueryRow(
		ctx,
		`
		INSERT INTO transaction_signing_keys (
			id, tenant_id, application_id, key_id, status, public_key,
			private_key_ciphertext, private_key_nonce,
			private_key_envelope, private_key_envelope_provider,
			private_key_envelope_key_id
		)
		VALUES ($1,$2,$3,$4,'ACTIVE',$5,$6,$7,$8,NULLIF($9,''),NULLIF($10,''))
		RETURNING
			id, tenant_id, application_id, key_id, status, public_key,
			created_at, retired_at
		`,
		key.ID, tenantID, applicationID, key.KeyID, publicKey,
		protected.LegacyCiphertext, protected.LegacyNonce, protected.Envelope,
		protected.EnvelopeProvider, protected.EnvelopeKeyID,
	).Scan(
		&key.ID, &key.TenantID, &key.ApplicationID, &key.KeyID,
		&key.Status, &key.PublicKey, &key.CreatedAt, &key.RetiredAt,
	)
	if err != nil {
		return SigningKey{}, nil, fmt.Errorf("insert transaction signing key: %w", err)
	}
	if err := tx.Commit(ctx); err != nil {
		return SigningKey{}, nil, err
	}
	return key, privateKey, nil
}

func (r *Repository) RotateSigningKey(
	ctx context.Context,
	tenantID, applicationID string,
) (SigningKey, error) {
	tx, err := r.db.Begin(ctx)
	if err != nil {
		return SigningKey{}, err
	}
	defer tx.Rollback(ctx)

	if _, err := tx.Exec(ctx, `SELECT pg_advisory_xact_lock(hashtext($1))`,
		"prac2fa:txn-signing:"+applicationID); err != nil {
		return SigningKey{}, err
	}

	_, err = tx.Exec(
		ctx,
		`
		UPDATE transaction_signing_keys
		SET status='RETIRING', retired_at=NOW()
		WHERE tenant_id=$1 AND application_id=$2 AND status='ACTIVE'
		`,
		tenantID, applicationID,
	)
	if err != nil {
		return SigningKey{}, err
	}

	publicKey, privateKey, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		return SigningKey{}, err
	}
	id := uuid.NewString()
	keyID := "txn_" + strings.ReplaceAll(id, "-", "")[:20]
	protected, err := r.vault.Protect(
		ctx, privateKey, signingKeyAAD(applicationID, keyID),
	)
	if err != nil {
		return SigningKey{}, err
	}

	var key SigningKey
	err = tx.QueryRow(
		ctx,
		`
		INSERT INTO transaction_signing_keys (
			id, tenant_id, application_id, key_id, status, public_key,
			private_key_ciphertext, private_key_nonce,
			private_key_envelope, private_key_envelope_provider,
			private_key_envelope_key_id
		)
		VALUES ($1,$2,$3,$4,'ACTIVE',$5,$6,$7,$8,NULLIF($9,''),NULLIF($10,''))
		RETURNING id, tenant_id, application_id, key_id, status, public_key,
			created_at, retired_at
		`,
		id, tenantID, applicationID, keyID, publicKey,
		protected.LegacyCiphertext, protected.LegacyNonce, protected.Envelope,
		protected.EnvelopeProvider, protected.EnvelopeKeyID,
	).Scan(
		&key.ID, &key.TenantID, &key.ApplicationID, &key.KeyID,
		&key.Status, &key.PublicKey, &key.CreatedAt, &key.RetiredAt,
	)
	if err != nil {
		return SigningKey{}, err
	}
	if err := tx.Commit(ctx); err != nil {
		return SigningKey{}, err
	}
	return key, nil
}

func (r *Repository) ListSigningKeys(
	ctx context.Context,
	tenantID, applicationID string,
) ([]SigningKey, error) {
	rows, err := r.db.Query(
		ctx,
		`
		SELECT id, tenant_id, application_id, key_id, status, public_key,
			created_at, retired_at
		FROM transaction_signing_keys
		WHERE tenant_id=$1 AND application_id=$2
		  AND (status='ACTIVE' OR retired_at > NOW() - INTERVAL '24 hours')
		ORDER BY created_at DESC
		`,
		tenantID, applicationID,
	)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	items := []SigningKey{}
	for rows.Next() {
		var item SigningKey
		if err := rows.Scan(
			&item.ID, &item.TenantID, &item.ApplicationID,
			&item.KeyID, &item.Status, &item.PublicKey,
			&item.CreatedAt, &item.RetiredAt,
		); err != nil {
			return nil, err
		}
		items = append(items, item)
	}
	return items, rows.Err()
}

func (r *Repository) ListSigningKeysByApplication(
	ctx context.Context,
	applicationID string,
) ([]SigningKey, error) {
	rows, err := r.db.Query(
		ctx,
		`
		SELECT id, tenant_id, application_id, key_id, status, public_key,
			created_at, retired_at
		FROM transaction_signing_keys
		WHERE application_id=$1
		  AND (status='ACTIVE' OR retired_at > NOW() - INTERVAL '24 hours')
		ORDER BY created_at DESC
		`,
		applicationID,
	)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	items := []SigningKey{}
	for rows.Next() {
		var item SigningKey
		if err := rows.Scan(
			&item.ID, &item.TenantID, &item.ApplicationID,
			&item.KeyID, &item.Status, &item.PublicKey,
			&item.CreatedAt, &item.RetiredAt,
		); err != nil {
			return nil, err
		}
		items = append(items, item)
	}
	return items, rows.Err()
}

func (r *Repository) GetSigningKeyByKID(
	ctx context.Context,
	applicationID, kid string,
) (SigningKey, error) {
	var item SigningKey
	err := r.db.QueryRow(
		ctx,
		`
		SELECT id, tenant_id, application_id, key_id, status, public_key,
			created_at, retired_at
		FROM transaction_signing_keys
		WHERE application_id=$1 AND key_id=$2
		  AND (status='ACTIVE' OR retired_at > NOW() - INTERVAL '24 hours')
		`,
		applicationID, kid,
	).Scan(
		&item.ID, &item.TenantID, &item.ApplicationID,
		&item.KeyID, &item.Status, &item.PublicKey,
		&item.CreatedAt, &item.RetiredAt,
	)
	if errors.Is(err, pgx.ErrNoRows) {
		return SigningKey{}, ErrNotFound
	}
	return item, err
}

func (r *Repository) RecordEvent(
	ctx context.Context,
	tenantID, applicationID string,
	identityID *string,
	transactionID *string,
	eventType string,
	metadata map[string]any,
) error {
	if metadata == nil {
		metadata = map[string]any{}
	}
	raw, err := json.Marshal(metadata)
	if err != nil {
		return fmt.Errorf("marshal transaction event metadata: %w", err)
	}
	_, err = r.db.Exec(
		ctx,
		`
		INSERT INTO transaction_authorization_events (
			tenant_id, application_id, identity_id, transaction_id,
			event_type, metadata
		)
		VALUES ($1,$2,$3,$4,$5,$6::jsonb)
		`,
		tenantID, applicationID, identityID, transactionID, eventType, raw,
	)
	if err != nil {
		return fmt.Errorf("record transaction authorization event: %w", err)
	}
	return nil
}
