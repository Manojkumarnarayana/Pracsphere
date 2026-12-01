BEGIN;

CREATE TABLE security_users (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    external_subject varchar(160) NOT NULL,
    display_name varchar(160) NOT NULL,
    email varchar(254),
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (organisation_id, external_subject)
);
CREATE INDEX ix_security_users_organisation_id ON security_users(organisation_id);

CREATE TABLE security_roles (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    code varchar(80) NOT NULL,
    name varchar(160) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    UNIQUE (organisation_id, code)
);
CREATE INDEX ix_security_roles_organisation_id ON security_roles(organisation_id);

CREATE TABLE security_permissions (
    id varchar(36) PRIMARY KEY,
    code varchar(120) NOT NULL UNIQUE,
    name varchar(180) NOT NULL
);

CREATE TABLE role_permissions (
    id varchar(36) PRIMARY KEY,
    role_id varchar(36) NOT NULL REFERENCES security_roles(id),
    permission_id varchar(36) NOT NULL REFERENCES security_permissions(id),
    UNIQUE (role_id, permission_id)
);
CREATE INDEX ix_role_permissions_role_id ON role_permissions(role_id);
CREATE INDEX ix_role_permissions_permission_id ON role_permissions(permission_id);

CREATE TABLE user_role_assignments (
    id varchar(36) PRIMARY KEY,
    user_id varchar(36) NOT NULL REFERENCES security_users(id),
    role_id varchar(36) NOT NULL REFERENCES security_roles(id),
    legal_entity_id varchar(36) REFERENCES legal_entities(id),
    active boolean NOT NULL DEFAULT true,
    UNIQUE (user_id, role_id, legal_entity_id)
);
CREATE INDEX ix_user_role_assignments_user_id ON user_role_assignments(user_id);
CREATE INDEX ix_user_role_assignments_role_id ON user_role_assignments(role_id);
CREATE INDEX ix_user_role_assignments_legal_entity_id ON user_role_assignments(legal_entity_id);

CREATE TABLE approval_policies (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    code varchar(80) NOT NULL,
    name varchar(160) NOT NULL,
    resource_type varchar(120) NOT NULL,
    action varchar(80) NOT NULL,
    required_permission_code varchar(120) NOT NULL,
    prevent_self_approval boolean NOT NULL DEFAULT true,
    status varchar(24) NOT NULL DEFAULT 'active',
    UNIQUE (organisation_id, code),
    CHECK (status IN ('active','inactive'))
);
CREATE INDEX ix_approval_policies_organisation_id ON approval_policies(organisation_id);

CREATE TABLE approval_requests (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) REFERENCES legal_entities(id),
    policy_id varchar(36) NOT NULL REFERENCES approval_policies(id),
    resource_type varchar(120) NOT NULL,
    resource_id varchar(120) NOT NULL,
    requested_by_user_id varchar(36) NOT NULL REFERENCES security_users(id),
    decided_by_user_id varchar(36) REFERENCES security_users(id),
    status varchar(24) NOT NULL DEFAULT 'pending',
    note text,
    requested_at timestamptz NOT NULL DEFAULT now(),
    decided_at timestamptz,
    CHECK (status IN ('pending','approved','rejected','cancelled'))
);
CREATE INDEX ix_approval_requests_organisation_id ON approval_requests(organisation_id);
CREATE INDEX ix_approval_requests_legal_entity_id ON approval_requests(legal_entity_id);
CREATE INDEX ix_approval_requests_policy_id ON approval_requests(policy_id);

CREATE TABLE audit_events (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) REFERENCES organisations(id),
    legal_entity_id varchar(36) REFERENCES legal_entities(id),
    actor_user_id varchar(36) REFERENCES security_users(id),
    action varchar(120) NOT NULL,
    resource_type varchar(120),
    resource_id varchar(120),
    outcome varchar(24) NOT NULL,
    request_id varchar(80),
    metadata_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_events_organisation_id ON audit_events(organisation_id);
CREATE INDEX ix_audit_events_legal_entity_id ON audit_events(legal_entity_id);
CREATE INDEX ix_audit_events_actor_user_id ON audit_events(actor_user_id);
CREATE INDEX ix_audit_events_request_id ON audit_events(request_id);

CREATE TABLE request_history (
    id varchar(36) PRIMARY KEY,
    request_id varchar(80) NOT NULL UNIQUE,
    actor_subject varchar(160),
    method varchar(16) NOT NULL,
    path varchar(500) NOT NULL,
    status_code integer NOT NULL,
    duration_ms integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (duration_ms >= 0)
);

COMMIT;
