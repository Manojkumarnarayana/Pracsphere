package identity

import (
	"context"
	"errors"
	"fmt"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

var (
	ErrNotFound           = errors.New("identity not found")
	ErrExternalIDConflict = errors.New("external user already mapped")
)

type Repository struct {
	db *pgxpool.Pool
}

func NewRepository(db *pgxpool.Pool) *Repository {
	return &Repository{db: db}
}

func (r *Repository) Create(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input CreateInput,
) (Identity, error) {
	var item Identity

	err := r.db.QueryRow(
		ctx,
		`
INSERT INTO identities (
tenant_id,
application_id,
external_user_id,
display_name,
email,
status,
metadata
)
VALUES ($1, $2, $3, NULLIF($4, ''), NULLIF($5, ''), 'ACTIVE', $6)
RETURNING
id,
tenant_id,
application_id,
external_user_id,
COALESCE(display_name, ''),
COALESCE(email, ''),
status,
metadata,
created_at,
updated_at
`,
		tenantID,
		applicationID,
		input.ExternalUserID,
		input.DisplayName,
		input.Email,
		input.Metadata,
	).Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.ExternalUserID,
		&item.DisplayName,
		&item.Email,
		&item.Status,
		&item.Metadata,
		&item.CreatedAt,
		&item.UpdatedAt,
	)
	if err != nil {
		if isUniqueViolation(err) {
			return Identity{}, ErrExternalIDConflict
		}

		return Identity{}, fmt.Errorf("create identity: %w", err)
	}

	return item, nil
}

func (r *Repository) Get(
	ctx context.Context,
	tenantID string,
	applicationID string,
	id string,
) (Identity, error) {
	return r.getOne(
		ctx,
		`
SELECT
id,
tenant_id,
application_id,
external_user_id,
COALESCE(display_name, ''),
COALESCE(email, ''),
status,
metadata,
created_at,
updated_at
FROM identities
WHERE id = $1
  AND tenant_id = $2
  AND application_id = $3
`,
		id,
		tenantID,
		applicationID,
	)
}

func (r *Repository) GetByExternalUserID(
	ctx context.Context,
	tenantID string,
	applicationID string,
	externalUserID string,
) (Identity, error) {
	return r.getOne(
		ctx,
		`
SELECT
id,
tenant_id,
application_id,
external_user_id,
COALESCE(display_name, ''),
COALESCE(email, ''),
status,
metadata,
created_at,
updated_at
FROM identities
WHERE external_user_id = $1
  AND tenant_id = $2
  AND application_id = $3
`,
		externalUserID,
		tenantID,
		applicationID,
	)
}

func (r *Repository) List(
	ctx context.Context,
	tenantID string,
	applicationID string,
	status string,
	limit int,
	offset int,
) ([]Identity, error) {
	query := `
SELECT
id,
tenant_id,
application_id,
external_user_id,
COALESCE(display_name, ''),
COALESCE(email, ''),
status,
metadata,
created_at,
updated_at
FROM identities
WHERE tenant_id = $1
  AND application_id = $2
  AND ($3 = '' OR status = $3)
ORDER BY created_at DESC
LIMIT $4 OFFSET $5
`

	rows, err := r.db.Query(
		ctx,
		query,
		tenantID,
		applicationID,
		status,
		limit,
		offset,
	)
	if err != nil {
		return nil, fmt.Errorf("list identities: %w", err)
	}
	defer rows.Close()

	items := make([]Identity, 0)

	for rows.Next() {
		var item Identity

		if err := rows.Scan(
			&item.ID,
			&item.TenantID,
			&item.ApplicationID,
			&item.ExternalUserID,
			&item.DisplayName,
			&item.Email,
			&item.Status,
			&item.Metadata,
			&item.CreatedAt,
			&item.UpdatedAt,
		); err != nil {
			return nil, fmt.Errorf("scan identity: %w", err)
		}

		items = append(items, item)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("iterate identities: %w", err)
	}

	return items, nil
}

func (r *Repository) UpdateStatus(
	ctx context.Context,
	tenantID string,
	applicationID string,
	id string,
	status string,
) (Identity, error) {
	var item Identity

	err := r.db.QueryRow(
		ctx,
		`
UPDATE identities
SET status = $4,
    updated_at = NOW()
WHERE id = $1
  AND tenant_id = $2
  AND application_id = $3
RETURNING
id,
tenant_id,
application_id,
external_user_id,
COALESCE(display_name, ''),
COALESCE(email, ''),
status,
metadata,
created_at,
updated_at
`,
		id,
		tenantID,
		applicationID,
		status,
	).Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.ExternalUserID,
		&item.DisplayName,
		&item.Email,
		&item.Status,
		&item.Metadata,
		&item.CreatedAt,
		&item.UpdatedAt,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return Identity{}, ErrNotFound
	}
	if err != nil {
		return Identity{}, fmt.Errorf("update identity status: %w", err)
	}

	return item, nil
}

func (r *Repository) getOne(
	ctx context.Context,
	query string,
	args ...any,
) (Identity, error) {
	var item Identity

	err := r.db.QueryRow(
		ctx,
		query,
		args...,
	).Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.ExternalUserID,
		&item.DisplayName,
		&item.Email,
		&item.Status,
		&item.Metadata,
		&item.CreatedAt,
		&item.UpdatedAt,
	)

	if errors.Is(err, pgx.ErrNoRows) {
		return Identity{}, ErrNotFound
	}
	if err != nil {
		return Identity{}, fmt.Errorf("get identity: %w", err)
	}

	return item, nil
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
