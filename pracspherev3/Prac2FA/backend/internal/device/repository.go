package device

import (
	"context"
	"errors"
	"fmt"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type Repository struct {
	db *pgxpool.Pool
}

func NewRepository(db *pgxpool.Pool) *Repository {
	return &Repository{db: db}
}

const selectDeviceColumns = `
d.id,
d.identity_id,
COALESCE(d.name, ''),
COALESCE(d.platform, ''),
COALESCE(d.key_algorithm, 'ED25519'),
COALESCE(d.key_thumbprint, ''),
COALESCE(d.public_key, ''),
d.trusted,
d.revoked,
d.metadata,
d.registered_at,
d.trusted_at,
d.revoked_at,
d.last_seen_at,
d.created_at,
d.updated_at`

func scanDevice(row pgx.Row) (Device, error) {
	var item Device

	err := row.Scan(
		&item.ID,
		&item.IdentityID,
		&item.Name,
		&item.Platform,
		&item.KeyAlgorithm,
		&item.KeyThumbprint,
		&item.PublicKey,
		&item.Trusted,
		&item.Revoked,
		&item.Metadata,
		&item.RegisteredAt,
		&item.TrustedAt,
		&item.RevokedAt,
		&item.LastSeenAt,
		&item.CreatedAt,
		&item.UpdatedAt,
	)

	return item, err
}

func (r *Repository) Create(
	ctx context.Context,
	identityID string,
	name string,
	platform string,
	publicKey string,
	thumbprint string,
	metadata map[string]any,
) (Device, error) {
	var item Device

	err := r.db.QueryRow(
		ctx,
		`
INSERT INTO devices (
identity_id,
name,
platform,
public_key,
key_algorithm,
key_thumbprint,
trusted,
revoked,
metadata,
registered_at
)
VALUES ($1, $2, $3, $4, 'ED25519', $5, FALSE, FALSE, $6, NOW())
RETURNING
id,
identity_id,
COALESCE(name, ''),
COALESCE(platform, ''),
COALESCE(key_algorithm, 'ED25519'),
COALESCE(key_thumbprint, ''),
COALESCE(public_key, ''),
trusted,
revoked,
metadata,
registered_at,
trusted_at,
revoked_at,
last_seen_at,
created_at,
updated_at
`,
		identityID,
		name,
		platform,
		publicKey,
		thumbprint,
		metadata,
	).Scan(
		&item.ID,
		&item.IdentityID,
		&item.Name,
		&item.Platform,
		&item.KeyAlgorithm,
		&item.KeyThumbprint,
		&item.PublicKey,
		&item.Trusted,
		&item.Revoked,
		&item.Metadata,
		&item.RegisteredAt,
		&item.TrustedAt,
		&item.RevokedAt,
		&item.LastSeenAt,
		&item.CreatedAt,
		&item.UpdatedAt,
	)
	if err != nil {
		return Device{}, fmt.Errorf("create device: %w", err)
	}

	return item, nil
}

func (r *Repository) List(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
) ([]Device, error) {
	rows, err := r.db.Query(
		ctx,
		`SELECT `+selectDeviceColumns+`
 FROM devices d
 JOIN identities i ON i.id = d.identity_id
 WHERE d.identity_id = $1
   AND i.tenant_id = $2
   AND i.application_id = $3
 ORDER BY d.created_at DESC`,
		identityID,
		tenantID,
		applicationID,
	)
	if err != nil {
		return nil, fmt.Errorf("list devices: %w", err)
	}
	defer rows.Close()

	items := make([]Device, 0)

	for rows.Next() {
		var item Device

		if err := rows.Scan(
			&item.ID,
			&item.IdentityID,
			&item.Name,
			&item.Platform,
			&item.KeyAlgorithm,
			&item.KeyThumbprint,
			&item.PublicKey,
			&item.Trusted,
			&item.Revoked,
			&item.Metadata,
			&item.RegisteredAt,
			&item.TrustedAt,
			&item.RevokedAt,
			&item.LastSeenAt,
			&item.CreatedAt,
			&item.UpdatedAt,
		); err != nil {
			return nil, fmt.Errorf("scan device: %w", err)
		}

		items = append(items, item)
	}

	return items, rows.Err()
}

func (r *Repository) Get(
	ctx context.Context,
	tenantID string,
	applicationID string,
	id string,
) (Device, error) {
	item, err := scanDevice(r.db.QueryRow(
		ctx,
		`SELECT `+selectDeviceColumns+`
 FROM devices d
 JOIN identities i ON i.id = d.identity_id
 WHERE d.id = $1
   AND i.tenant_id = $2
   AND i.application_id = $3`,
		id,
		tenantID,
		applicationID,
	))

	if errors.Is(err, pgx.ErrNoRows) {
		return Device{}, ErrNotFound
	}
	if err != nil {
		return Device{}, fmt.Errorf("get device: %w", err)
	}

	return item, nil
}

func (r *Repository) SetTrusted(
	ctx context.Context,
	tenantID string,
	applicationID string,
	id string,
	trusted bool,
) (Device, error) {
	var item Device

	err := r.db.QueryRow(
		ctx,
		`
UPDATE devices d
SET trusted = $4,
    trusted_at = CASE WHEN $4 THEN COALESCE(d.trusted_at, NOW()) ELSE NULL END,
    updated_at = NOW()
FROM identities i
WHERE d.id = $1
  AND i.id = d.identity_id
  AND i.tenant_id = $2
  AND i.application_id = $3
  AND d.revoked = FALSE
RETURNING
d.id,
d.identity_id,
COALESCE(d.name, ''),
COALESCE(d.platform, ''),
COALESCE(d.key_algorithm, 'ED25519'),
COALESCE(d.key_thumbprint, ''),
COALESCE(d.public_key, ''),
d.trusted,
d.revoked,
d.metadata,
d.registered_at,
d.trusted_at,
d.revoked_at,
d.last_seen_at,
d.created_at,
d.updated_at
`,
		id,
		tenantID,
		applicationID,
		trusted,
	).Scan(
		&item.ID,
		&item.IdentityID,
		&item.Name,
		&item.Platform,
		&item.KeyAlgorithm,
		&item.KeyThumbprint,
		&item.PublicKey,
		&item.Trusted,
		&item.Revoked,
		&item.Metadata,
		&item.RegisteredAt,
		&item.TrustedAt,
		&item.RevokedAt,
		&item.LastSeenAt,
		&item.CreatedAt,
		&item.UpdatedAt,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		existing, getErr := r.Get(ctx, tenantID, applicationID, id)
		if getErr != nil {
			return Device{}, getErr
		}
		if existing.Revoked {
			return Device{}, ErrRevoked
		}
		return Device{}, ErrNotFound
	}
	if err != nil {
		return Device{}, fmt.Errorf("set device trust: %w", err)
	}

	return item, nil
}

func (r *Repository) Revoke(
	ctx context.Context,
	tenantID string,
	applicationID string,
	id string,
) (Device, error) {
	var item Device

	err := r.db.QueryRow(
		ctx,
		`
UPDATE devices d
SET revoked = TRUE,
    trusted = FALSE,
    revoked_at = COALESCE(d.revoked_at, NOW()),
    trusted_at = NULL,
    updated_at = NOW()
FROM identities i
WHERE d.id = $1
  AND i.id = d.identity_id
  AND i.tenant_id = $2
  AND i.application_id = $3
RETURNING
d.id,
d.identity_id,
COALESCE(d.name, ''),
COALESCE(d.platform, ''),
COALESCE(d.key_algorithm, 'ED25519'),
COALESCE(d.key_thumbprint, ''),
COALESCE(d.public_key, ''),
d.trusted,
d.revoked,
d.metadata,
d.registered_at,
d.trusted_at,
d.revoked_at,
d.last_seen_at,
d.created_at,
d.updated_at
`,
		id,
		tenantID,
		applicationID,
	).Scan(
		&item.ID,
		&item.IdentityID,
		&item.Name,
		&item.Platform,
		&item.KeyAlgorithm,
		&item.KeyThumbprint,
		&item.PublicKey,
		&item.Trusted,
		&item.Revoked,
		&item.Metadata,
		&item.RegisteredAt,
		&item.TrustedAt,
		&item.RevokedAt,
		&item.LastSeenAt,
		&item.CreatedAt,
		&item.UpdatedAt,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return Device{}, ErrNotFound
	}
	if err != nil {
		return Device{}, fmt.Errorf("revoke device: %w", err)
	}

	return item, nil
}
