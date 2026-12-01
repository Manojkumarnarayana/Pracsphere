package audit

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/pracsphere/prac2fa/internal/telemetry"
)

type Repository struct {
	db *pgxpool.Pool
}

type canonicalEvent struct {
	ID            string         `json:"id"`
	TenantID      *string        `json:"tenant_id,omitempty"`
	ApplicationID *string        `json:"application_id,omitempty"`
	IdentityID    *string        `json:"identity_id,omitempty"`
	ChallengeID   *string        `json:"challenge_id,omitempty"`
	EventType     string         `json:"event_type"`
	Result        string         `json:"result"`
	Severity      string         `json:"severity"`
	ActorType     string         `json:"actor_type"`
	ActorID       string         `json:"actor_id,omitempty"`
	Source        string         `json:"source"`
	RequestID     string         `json:"request_id,omitempty"`
	Metadata      map[string]any `json:"metadata"`
	CreatedAt     time.Time      `json:"created_at"`
}

func NewRepository(db *pgxpool.Pool) *Repository {
	return &Repository{db: db}
}

func (r *Repository) Record(
	ctx context.Context,
	input RecordInput,
) error {
	if input.Result == "" {
		input.Result = "SUCCESS"
	}

	if input.Severity == "" {
		input.Severity = ClassifySeverity(input.EventType)
	}

	if input.ActorType == "" {
		input.ActorType = "SYSTEM"
	}

	if input.Source == "" {
		input.Source = "API"
	}

	input.Metadata = telemetry.SanitizeMetadata(input.Metadata)

	eventID := uuid.NewString()
	createdAt := time.Now().UTC().Truncate(time.Microsecond)

	tx, err := r.db.Begin(ctx)
	if err != nil {
		return fmt.Errorf("begin audit transaction: %w", err)
	}
	defer func() {
		_ = tx.Rollback(ctx)
	}()

	scopeKey := "global"
	if input.TenantID != nil && *input.TenantID != "" {
		scopeKey = "tenant:" + *input.TenantID
	}

	if _, err := tx.Exec(
		ctx,
		`SELECT pg_advisory_xact_lock(hashtext($1))`,
		scopeKey,
	); err != nil {
		return fmt.Errorf("lock audit chain: %w", err)
	}

	previousHash := ""

	err = tx.QueryRow(
		ctx,
		`
SELECT event_hash
FROM audit_logs
WHERE tenant_id IS NOT DISTINCT FROM NULLIF($1, '')::uuid
  AND event_hash IS NOT NULL
ORDER BY chain_sequence DESC
LIMIT 1
`,
		stringValue(input.TenantID),
	).Scan(&previousHash)

	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return fmt.Errorf("load previous audit hash: %w", err)
	}

	eventHash, err := calculateHash(
		previousHash,
		canonicalEvent{
			ID:            eventID,
			TenantID:      input.TenantID,
			ApplicationID: input.ApplicationID,
			IdentityID:    input.IdentityID,
			ChallengeID:   input.ChallengeID,
			EventType:     input.EventType,
			Result:        input.Result,
			Severity:      input.Severity,
			ActorType:     input.ActorType,
			ActorID:       input.ActorID,
			Source:        input.Source,
			RequestID:     input.RequestID,
			Metadata:      input.Metadata,
			CreatedAt:     createdAt,
		},
	)
	if err != nil {
		return err
	}

	payload, err := json.Marshal(input.Metadata)
	if err != nil {
		return fmt.Errorf("marshal audit metadata: %w", err)
	}

	_, err = tx.Exec(
		ctx,
		`
INSERT INTO audit_logs (
id,
tenant_id,
application_id,
identity_id,
event_type,
result,
request_id,
challenge_id,
ip_address,
user_agent,
metadata,
severity,
actor_type,
actor_id,
source,
previous_hash,
event_hash,
chain_version,
created_at
)
VALUES (
$1,
$2,
$3,
$4,
$5,
$6,
$7,
$8,
NULLIF($9, '')::inet,
$10,
$11::jsonb,
$12,
$13,
NULLIF($14, ''),
$15,
NULLIF($16, ''),
$17,
1,
$18
)
`,
		eventID,
		input.TenantID,
		input.ApplicationID,
		input.IdentityID,
		input.EventType,
		input.Result,
		input.RequestID,
		input.ChallengeID,
		input.IPAddress,
		input.UserAgent,
		string(payload),
		input.Severity,
		input.ActorType,
		input.ActorID,
		input.Source,
		previousHash,
		eventHash,
		createdAt,
	)
	if err != nil {
		return fmt.Errorf("record audit event: %w", err)
	}

	if err := tx.Commit(ctx); err != nil {
		return fmt.Errorf("commit audit event: %w", err)
	}

	return nil
}

func (r *Repository) List(
	ctx context.Context,
	query Query,
) ([]Event, error) {
	if query.Limit <= 0 {
		query.Limit = 50
	}
	if query.Limit > 200 {
		query.Limit = 200
	}
	if query.Offset < 0 {
		query.Offset = 0
	}

	rows, err := r.db.Query(
		ctx,
		`
SELECT
id,
tenant_id,
application_id,
identity_id,
challenge_id,
event_type,
result,
COALESCE(severity, 'INFO'),
COALESCE(actor_type, 'SYSTEM'),
COALESCE(actor_id, ''),
COALESCE(source, 'API'),
COALESCE(request_id, ''),
COALESCE(ip_address::text, ''),
COALESCE(user_agent, ''),
metadata,
COALESCE(previous_hash, ''),
COALESCE(event_hash, ''),
COALESCE(chain_version, 0),
COALESCE(chain_sequence, 0),
created_at
FROM audit_logs
WHERE (
NULLIF($1, '') IS NULL OR
tenant_id = NULLIF($1, '')::uuid
)
  AND (
NULLIF($2, '') IS NULL OR
application_id = NULLIF($2, '')::uuid
  )
  AND (
NULLIF($3, '') IS NULL OR
identity_id = NULLIF($3, '')::uuid
  )
  AND (
NULLIF($4, '') IS NULL OR
challenge_id = NULLIF($4, '')::uuid
  )
  AND ($5 = '' OR event_type = $5)
  AND ($6 = '' OR result = $6)
  AND ($7 = '' OR severity = $7)
  AND ($8 = '' OR actor_type = $8)
  AND ($9 = '' OR request_id = $9)
  AND ($10::timestamptz IS NULL OR created_at >= $10)
  AND ($11::timestamptz IS NULL OR created_at <= $11)
ORDER BY created_at DESC, id DESC
LIMIT $12 OFFSET $13
`,
		query.TenantID,
		query.ApplicationID,
		query.IdentityID,
		query.ChallengeID,
		query.EventType,
		query.Result,
		query.Severity,
		query.ActorType,
		query.RequestID,
		query.From,
		query.To,
		query.Limit,
		query.Offset,
	)
	if err != nil {
		return nil, fmt.Errorf("list audit events: %w", err)
	}
	defer rows.Close()

	items := make([]Event, 0)

	for rows.Next() {
		item, err := scanEvent(rows)
		if err != nil {
			return nil, err
		}
		items = append(items, item)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("iterate audit events: %w", err)
	}

	return items, nil
}

func (r *Repository) Get(
	ctx context.Context,
	id string,
	tenantID string,
	applicationID string,
) (Event, error) {
	row := r.db.QueryRow(
		ctx,
		`
SELECT
id,
tenant_id,
application_id,
identity_id,
challenge_id,
event_type,
result,
COALESCE(severity, 'INFO'),
COALESCE(actor_type, 'SYSTEM'),
COALESCE(actor_id, ''),
COALESCE(source, 'API'),
COALESCE(request_id, ''),
COALESCE(ip_address::text, ''),
COALESCE(user_agent, ''),
metadata,
COALESCE(previous_hash, ''),
COALESCE(event_hash, ''),
COALESCE(chain_version, 0),
COALESCE(chain_sequence, 0),
created_at
FROM audit_logs
WHERE id = $1
  AND (
NULLIF($2, '') IS NULL OR
tenant_id = NULLIF($2, '')::uuid
  )
  AND (
NULLIF($3, '') IS NULL OR
application_id = NULLIF($3, '')::uuid
  )
`,
		id,
		tenantID,
		applicationID,
	)

	item, err := scanEvent(row)
	if errors.Is(err, pgx.ErrNoRows) {
		return Event{}, pgx.ErrNoRows
	}
	if err != nil {
		return Event{}, err
	}

	return item, nil
}

func (r *Repository) VerifyTenantChain(
	ctx context.Context,
	tenantID string,
) (ChainVerification, error) {
	rows, err := r.db.Query(
		ctx,
		`
SELECT
id,
tenant_id,
application_id,
identity_id,
challenge_id,
event_type,
result,
COALESCE(severity, 'INFO'),
COALESCE(actor_type, 'SYSTEM'),
COALESCE(actor_id, ''),
COALESCE(source, 'API'),
COALESCE(request_id, ''),
metadata,
COALESCE(previous_hash, ''),
COALESCE(event_hash, ''),
COALESCE(chain_version, 0),
COALESCE(chain_sequence, 0),
created_at
FROM audit_logs
WHERE tenant_id = $1::uuid
  AND event_hash IS NOT NULL
ORDER BY chain_sequence ASC
`,
		tenantID,
	)
	if err != nil {
		return ChainVerification{}, fmt.Errorf("load audit chain: %w", err)
	}
	defer rows.Close()

	result := ChainVerification{
		TenantID:     tenantID,
		Valid:        true,
		ChainVersion: 1,
	}

	expectedPrevious := ""

	for rows.Next() {
		var item Event

		if err := rows.Scan(
			&item.ID,
			&item.TenantID,
			&item.ApplicationID,
			&item.IdentityID,
			&item.ChallengeID,
			&item.EventType,
			&item.Result,
			&item.Severity,
			&item.ActorType,
			&item.ActorID,
			&item.Source,
			&item.RequestID,
			&item.Metadata,
			&item.PreviousHash,
			&item.EventHash,
			&item.ChainVersion,
			&item.ChainSequence,
			&item.CreatedAt,
		); err != nil {
			return ChainVerification{}, fmt.Errorf("scan audit chain: %w", err)
		}

		result.CheckedEvents++

		if item.PreviousHash != expectedPrevious {
			result.Valid = false
			result.FirstInvalidID = item.ID
			return result, nil
		}

		calculated, err := calculateHash(
			item.PreviousHash,
			canonicalEvent{
				ID:            item.ID,
				TenantID:      item.TenantID,
				ApplicationID: item.ApplicationID,
				IdentityID:    item.IdentityID,
				ChallengeID:   item.ChallengeID,
				EventType:     item.EventType,
				Result:        item.Result,
				Severity:      item.Severity,
				ActorType:     item.ActorType,
				ActorID:       item.ActorID,
				Source:        item.Source,
				RequestID:     item.RequestID,
				Metadata:      item.Metadata,
				CreatedAt:     item.CreatedAt.UTC().Truncate(time.Microsecond),
			},
		)
		if err != nil {
			return ChainVerification{}, err
		}

		if calculated != item.EventHash {
			result.Valid = false
			result.FirstInvalidID = item.ID
			return result, nil
		}

		expectedPrevious = item.EventHash
		result.LastEventHash = item.EventHash
	}

	if err := rows.Err(); err != nil {
		return ChainVerification{}, fmt.Errorf("iterate audit chain: %w", err)
	}

	return result, nil
}

type rowScanner interface {
	Scan(dest ...any) error
}

func scanEvent(row rowScanner) (Event, error) {
	var item Event

	if err := row.Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.IdentityID,
		&item.ChallengeID,
		&item.EventType,
		&item.Result,
		&item.Severity,
		&item.ActorType,
		&item.ActorID,
		&item.Source,
		&item.RequestID,
		&item.IPAddress,
		&item.UserAgent,
		&item.Metadata,
		&item.PreviousHash,
		&item.EventHash,
		&item.ChainVersion,
		&item.ChainSequence,
		&item.CreatedAt,
	); err != nil {
		return Event{}, err
	}

	return item, nil
}

func calculateHash(
	previousHash string,
	event canonicalEvent,
) (string, error) {
	payload, err := json.Marshal(event)
	if err != nil {
		return "", fmt.Errorf("marshal canonical audit event: %w", err)
	}

	sum := sha256.Sum256(
		append(
			append([]byte(previousHash), '\n'),
			payload...,
		),
	)

	return hex.EncodeToString(sum[:]), nil
}

func stringValue(value *string) string {
	if value == nil {
		return ""
	}

	return *value
}
