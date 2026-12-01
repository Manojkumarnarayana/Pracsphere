package conditionalaccess

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type Repository struct {
	db *pgxpool.Pool
}

func NewRepository(db *pgxpool.Pool) *Repository {
	return &Repository{db: db}
}

func (r *Repository) ListPolicies(
	ctx context.Context,
	tenantID string,
	applicationID string,
) ([]Policy, error) {
	rows, err := r.db.Query(
		ctx,
		`
		SELECT
			id::text,
			tenant_id::text,
			application_id::text,
			name,
			COALESCE(description,''),
			priority,
			enabled,
			effect,
			required_strength,
			conditions,
			version,
			created_at,
			updated_at
		FROM conditional_access_policies
		WHERE tenant_id=$1 AND application_id=$2
		ORDER BY priority ASC, id ASC
		`,
		tenantID,
		applicationID,
	)
	if err != nil {
		return nil, fmt.Errorf("list conditional access policies: %w", err)
	}
	defer rows.Close()

	items := []Policy{}
	for rows.Next() {
		item, err := scanPolicy(rows)
		if err != nil {
			return nil, err
		}
		items = append(items, item)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("list conditional access policies: %w", err)
	}

	return items, nil
}

func (r *Repository) GetPolicy(
	ctx context.Context,
	tenantID string,
	applicationID string,
	policyID string,
) (Policy, error) {
	row := r.db.QueryRow(
		ctx,
		`
		SELECT
			id::text,
			tenant_id::text,
			application_id::text,
			name,
			COALESCE(description,''),
			priority,
			enabled,
			effect,
			required_strength,
			conditions,
			version,
			created_at,
			updated_at
		FROM conditional_access_policies
		WHERE id=$1 AND tenant_id=$2 AND application_id=$3
		`,
		policyID,
		tenantID,
		applicationID,
	)

	item, err := scanPolicy(row)
	if errors.Is(err, pgx.ErrNoRows) {
		return Policy{}, pgx.ErrNoRows
	}
	return item, err
}

func (r *Repository) CreatePolicy(
	ctx context.Context,
	tenantID string,
	applicationID string,
	input UpsertPolicyInput,
) (Policy, error) {
	conditionsJSON, err := json.Marshal(input.Conditions)
	if err != nil {
		return Policy{}, fmt.Errorf("encode conditional access conditions: %w", err)
	}

	row := r.db.QueryRow(
		ctx,
		`
		INSERT INTO conditional_access_policies (
			tenant_id,
			application_id,
			name,
			description,
			priority,
			enabled,
			effect,
			required_strength,
			conditions
		)
		VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9::jsonb)
		RETURNING
			id::text,
			tenant_id::text,
			application_id::text,
			name,
			COALESCE(description,''),
			priority,
			enabled,
			effect,
			required_strength,
			conditions,
			version,
			created_at,
			updated_at
		`,
		tenantID,
		applicationID,
		input.Name,
		input.Description,
		input.Priority,
		input.Enabled,
		input.Effect,
		input.RequiredStrength,
		string(conditionsJSON),
	)

	item, err := scanPolicy(row)
	if err != nil {
		return Policy{}, fmt.Errorf("create conditional access policy: %w", err)
	}
	return item, nil
}

func (r *Repository) UpdatePolicy(
	ctx context.Context,
	tenantID string,
	applicationID string,
	policyID string,
	input UpsertPolicyInput,
) (Policy, error) {
	conditionsJSON, err := json.Marshal(input.Conditions)
	if err != nil {
		return Policy{}, fmt.Errorf("encode conditional access conditions: %w", err)
	}

	row := r.db.QueryRow(
		ctx,
		`
		UPDATE conditional_access_policies
		SET
			name=$4,
			description=$5,
			priority=$6,
			enabled=$7,
			effect=$8,
			required_strength=$9,
			conditions=$10::jsonb,
			version=version+1,
			updated_at=NOW()
		WHERE id=$1 AND tenant_id=$2 AND application_id=$3
		RETURNING
			id::text,
			tenant_id::text,
			application_id::text,
			name,
			COALESCE(description,''),
			priority,
			enabled,
			effect,
			required_strength,
			conditions,
			version,
			created_at,
			updated_at
		`,
		policyID,
		tenantID,
		applicationID,
		input.Name,
		input.Description,
		input.Priority,
		input.Enabled,
		input.Effect,
		input.RequiredStrength,
		string(conditionsJSON),
	)

	item, err := scanPolicy(row)
	if errors.Is(err, pgx.ErrNoRows) {
		return Policy{}, pgx.ErrNoRows
	}
	if err != nil {
		return Policy{}, fmt.Errorf("update conditional access policy: %w", err)
	}
	return item, nil
}

func (r *Repository) DeletePolicy(
	ctx context.Context,
	tenantID string,
	applicationID string,
	policyID string,
) error {
	tag, err := r.db.Exec(
		ctx,
		`
		DELETE FROM conditional_access_policies
		WHERE id=$1 AND tenant_id=$2 AND application_id=$3
		`,
		policyID,
		tenantID,
		applicationID,
	)
	if err != nil {
		return fmt.Errorf("delete conditional access policy: %w", err)
	}
	if tag.RowsAffected() == 0 {
		return pgx.ErrNoRows
	}
	return nil
}

func (r *Repository) IdentityGroupIDs(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
) ([]string, error) {
	if strings.TrimSpace(identityID) == "" {
		return nil, nil
	}

	rows, err := r.db.Query(
		ctx,
		`
		SELECT DISTINCT g.id::text
		FROM scim_group_members gm
		JOIN scim_groups g
		  ON g.id=gm.group_id
		JOIN scim_connectors c
		  ON c.id=g.connector_id
		WHERE gm.identity_id=$1
		  AND c.tenant_id=$2
		  AND c.application_id=$3
		  AND c.status='ACTIVE'
		  AND g.deleted_at IS NULL
		ORDER BY g.id::text
		`,
		identityID,
		tenantID,
		applicationID,
	)
	if err != nil {
		return nil, fmt.Errorf("load identity SCIM groups: %w", err)
	}
	defer rows.Close()

	var items []string
	for rows.Next() {
		var id string
		if err := rows.Scan(&id); err != nil {
			return nil, fmt.Errorf("scan identity SCIM group: %w", err)
		}
		items = append(items, id)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("load identity SCIM groups: %w", err)
	}
	return items, nil
}

func (r *Repository) DeviceTrust(
	ctx context.Context,
	tenantID string,
	applicationID string,
	identityID string,
	deviceID string,
) (string, error) {
	if strings.TrimSpace(deviceID) == "" {
		return "NONE", nil
	}

	var trusted bool
	var revoked bool

	err := r.db.QueryRow(
		ctx,
		`
		SELECT trusted, revoked
		FROM devices
		WHERE id=$1
		  AND tenant_id=$2
		  AND application_id=$3
		  AND identity_id=$4
		`,
		deviceID,
		tenantID,
		applicationID,
		identityID,
	).Scan(&trusted, &revoked)

	if errors.Is(err, pgx.ErrNoRows) {
		return "NONE", nil
	}
	if err != nil {
		return "", fmt.Errorf("load device trust: %w", err)
	}

	if revoked {
		return "REVOKED", nil
	}
	if trusted {
		return "TRUSTED", nil
	}
	return "UNTRUSTED", nil
}

func (r *Repository) FederationProviderForHostedSession(
	ctx context.Context,
	hostedSessionID string,
) (string, error) {
	if strings.TrimSpace(hostedSessionID) == "" {
		return "", nil
	}

	var providerID string
	err := r.db.QueryRow(
		ctx,
		`
		SELECT provider_id::text
		FROM federation_sessions
		WHERE hosted_session_id=$1
		ORDER BY created_at DESC
		LIMIT 1
		`,
		hostedSessionID,
	).Scan(&providerID)

	if errors.Is(err, pgx.ErrNoRows) {
		return "", nil
	}
	if err != nil {
		return "", fmt.Errorf("load federation provider for hosted session: %w", err)
	}
	return providerID, nil
}

func (r *Repository) RecordEvaluation(
	ctx context.Context,
	item Evaluation,
	contextJSON map[string]any,
) (Evaluation, error) {
	traceJSON, err := json.Marshal(item.Trace)
	if err != nil {
		return item, fmt.Errorf("encode policy trace: %w", err)
	}
	matchedJSON, err := json.Marshal(item.MatchedPolicyIDs)
	if err != nil {
		return item, fmt.Errorf("encode matched policies: %w", err)
	}
	contextBytes, err := json.Marshal(contextJSON)
	if err != nil {
		return item, fmt.Errorf("encode conditional access context: %w", err)
	}
	groupJSON, err := json.Marshal(item.SCIMGroupIDs)
	if err != nil {
		return item, fmt.Errorf("encode SCIM groups: %w", err)
	}

	err = r.db.QueryRow(
		ctx,
		`
		INSERT INTO conditional_access_evaluations (
			tenant_id,
			application_id,
			identity_id,
			decision,
			requested_method,
			requested_strength,
			required_strength,
			risk_score,
			risk_level,
			device_trust,
			federation_provider_id,
			scim_group_ids,
			matched_policy_ids,
			trace,
			context,
			simulated
		)
		VALUES (
			$1,$2,NULLIF($3,'')::uuid,$4,$5,$6,$7,$8,$9,$10,
			NULLIF($11,''),$12::jsonb,$13::jsonb,$14::jsonb,$15::jsonb,$16
		)
		RETURNING id::text, created_at
		`,
		item.TenantID,
		item.ApplicationID,
		item.IdentityID,
		item.Decision,
		item.RequestedMethod,
		item.RequestedStrength,
		item.RequiredStrength,
		item.RiskScore,
		item.RiskLevel,
		item.DeviceTrust,
		item.FederationProviderID,
		string(groupJSON),
		string(matchedJSON),
		string(traceJSON),
		string(contextBytes),
		item.Simulated,
	).Scan(&item.ID, &item.CreatedAt)

	if err != nil {
		return item, fmt.Errorf("record conditional access evaluation: %w", err)
	}
	return item, nil
}

func (r *Repository) ListEvaluations(
	ctx context.Context,
	tenantID string,
	applicationID string,
	limit int,
) ([]Evaluation, error) {
	if limit < 1 {
		limit = 50
	}
	if limit > 200 {
		limit = 200
	}

	rows, err := r.db.Query(
		ctx,
		`
		SELECT
			id::text,
			tenant_id::text,
			application_id::text,
			COALESCE(identity_id::text,''),
			decision,
			requested_method,
			requested_strength,
			required_strength,
			risk_score,
			COALESCE(risk_level,''),
			device_trust,
			COALESCE(federation_provider_id,''),
			scim_group_ids,
			matched_policy_ids,
			trace,
			simulated,
			created_at
		FROM conditional_access_evaluations
		WHERE tenant_id=$1 AND application_id=$2
		ORDER BY created_at DESC
		LIMIT $3
		`,
		tenantID,
		applicationID,
		limit,
	)
	if err != nil {
		return nil, fmt.Errorf("list conditional access evaluations: %w", err)
	}
	defer rows.Close()

	items := []Evaluation{}
	for rows.Next() {
		var item Evaluation
		var groupsRaw []byte
		var matchedRaw []byte
		var traceRaw []byte

		if err := rows.Scan(
			&item.ID,
			&item.TenantID,
			&item.ApplicationID,
			&item.IdentityID,
			&item.Decision,
			&item.RequestedMethod,
			&item.RequestedStrength,
			&item.RequiredStrength,
			&item.RiskScore,
			&item.RiskLevel,
			&item.DeviceTrust,
			&item.FederationProviderID,
			&groupsRaw,
			&matchedRaw,
			&traceRaw,
			&item.Simulated,
			&item.CreatedAt,
		); err != nil {
			return nil, fmt.Errorf("scan conditional access evaluation: %w", err)
		}

		if len(groupsRaw) > 0 {
			_ = json.Unmarshal(groupsRaw, &item.SCIMGroupIDs)
		}
		if len(matchedRaw) > 0 {
			_ = json.Unmarshal(matchedRaw, &item.MatchedPolicyIDs)
		}
		if len(traceRaw) > 0 {
			_ = json.Unmarshal(traceRaw, &item.Trace)
		}

		item.AllowedMethods = AllowedMethods(item.RequiredStrength)
		items = append(items, item)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("list conditional access evaluations: %w", err)
	}
	return items, nil
}

type rowScanner interface {
	Scan(dest ...any) error
}

func scanPolicy(row rowScanner) (Policy, error) {
	var item Policy
	var conditionsRaw []byte

	err := row.Scan(
		&item.ID,
		&item.TenantID,
		&item.ApplicationID,
		&item.Name,
		&item.Description,
		&item.Priority,
		&item.Enabled,
		&item.Effect,
		&item.RequiredStrength,
		&conditionsRaw,
		&item.Version,
		&item.CreatedAt,
		&item.UpdatedAt,
	)
	if err != nil {
		return Policy{}, err
	}

	if len(conditionsRaw) > 0 {
		if err := json.Unmarshal(conditionsRaw, &item.Conditions); err != nil {
			return Policy{}, fmt.Errorf("decode conditional access conditions: %w", err)
		}
	}

	return item, nil
}

// Keep time imported in this file for stable pgx scanning across build tags.
var _ = time.Time{}
