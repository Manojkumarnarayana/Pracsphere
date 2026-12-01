package apikey

import (
	"context"
	"errors"
	"fmt"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

var ErrApplicationNotFound = errors.New("application not found")

type Repository struct {
	db *pgxpool.Pool
}

func NewRepository(db *pgxpool.Pool) *Repository {
	return &Repository{db: db}
}

func (r *Repository) Create(
	ctx context.Context,
	applicationID string,
	input CreateInput,
) (CreatedAPIKey, error) {
	secret, prefix, hash, err := GenerateSecret()
	if err != nil {
		return CreatedAPIKey{}, err
	}

	var item CreatedAPIKey

	err = r.db.QueryRow(
		ctx,
		`
		INSERT INTO application_api_keys (
			tenant_id,
			application_id,
			name,
			key_prefix,
			key_hash,
			scopes,
			expires_at
		)
		SELECT
			a.tenant_id,
			a.id,
			$2,
			$3,
			$4,
			$5,
			$6
		FROM applications a
		WHERE a.id = $1
		  AND a.status = 'ACTIVE'
		RETURNING
			id,
			tenant_id,
			application_id,
			name,
			key_prefix,
			scopes,
			expires_at,
			last_used_at,
			revoked_at,
			created_at
		`,
		applicationID,
		input.Name,
		prefix,
		hash,
		input.Scopes,
		input.ExpiresAt,
	).Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.Name,
		&item.Prefix,
		&item.Scopes,
		&item.ExpiresAt,
		&item.LastUsedAt,
		&item.RevokedAt,
		&item.CreatedAt,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return CreatedAPIKey{}, ErrApplicationNotFound
	}
	if err != nil {
		return CreatedAPIKey{}, fmt.Errorf("create API key: %w", err)
	}

	item.Secret = secret

	return item, nil
}

func (r *Repository) ListByApplication(
	ctx context.Context,
	applicationID string,
) ([]APIKey, error) {
	rows, err := r.db.Query(
		ctx,
		`
		SELECT
			id,
			tenant_id,
			application_id,
			name,
			key_prefix,
			scopes,
			expires_at,
			last_used_at,
			revoked_at,
			created_at
		FROM application_api_keys
		WHERE application_id = $1
		ORDER BY created_at DESC
		`,
		applicationID,
	)
	if err != nil {
		return nil, fmt.Errorf("list API keys: %w", err)
	}
	defer rows.Close()

	items := make([]APIKey, 0)

	for rows.Next() {
		var item APIKey

		if err := rows.Scan(
			&item.ID,
			&item.TenantID,
			&item.ApplicationID,
			&item.Name,
			&item.Prefix,
			&item.Scopes,
			&item.ExpiresAt,
			&item.LastUsedAt,
			&item.RevokedAt,
			&item.CreatedAt,
		); err != nil {
			return nil, fmt.Errorf("scan API key: %w", err)
		}

		items = append(items, item)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("iterate API keys: %w", err)
	}

	return items, nil
}

func (r *Repository) Revoke(
	ctx context.Context,
	id string,
) (APIKey, error) {
	var item APIKey

	err := r.db.QueryRow(
		ctx,
		`
		UPDATE application_api_keys
		SET revoked_at = COALESCE(revoked_at, NOW())
		WHERE id = $1
		RETURNING
			id,
			tenant_id,
			application_id,
			name,
			key_prefix,
			scopes,
			expires_at,
			last_used_at,
			revoked_at,
			created_at
		`,
		id,
	).Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.Name,
		&item.Prefix,
		&item.Scopes,
		&item.ExpiresAt,
		&item.LastUsedAt,
		&item.RevokedAt,
		&item.CreatedAt,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return APIKey{}, ErrInvalidAPIKey
	}
	if err != nil {
		return APIKey{}, fmt.Errorf("revoke API key: %w", err)
	}

	return item, nil
}

func (r *Repository) Authenticate(
	ctx context.Context,
	secret string,
) (Principal, error) {
	hash := HashSecret(secret)

	var principal Principal

	err := r.db.QueryRow(
		ctx,
		`
		SELECT id, tenant_id, application_id, scopes
		FROM application_api_keys
		WHERE key_hash = $1
		  AND revoked_at IS NULL
		  AND (expires_at IS NULL OR expires_at > NOW())
		`,
		hash,
	).Scan(
		&principal.APIKeyID,
		&principal.TenantID,
		&principal.ApplicationID,
		&principal.Scopes,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return Principal{}, ErrInvalidAPIKey
	}
	if err != nil {
		return Principal{}, fmt.Errorf("authenticate API key: %w", err)
	}

	_, err = r.db.Exec(
		ctx,
		`
		UPDATE application_api_keys
		SET last_used_at = NOW()
		WHERE id = $1
		`,
		principal.APIKeyID,
	)
	if err != nil {
		return Principal{}, fmt.Errorf("update API key last_used_at: %w", err)
	}

	return principal, nil
}
