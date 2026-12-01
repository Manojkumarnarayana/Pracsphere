-- Demo organisation, legal entity and an `admin` user holding every permission.
-- Idempotent: safe to run after every migration run (new permissions are granted to the role).
INSERT INTO organisations (id, name) VALUES ('org-demo', 'Demo Organisation') ON CONFLICT (id) DO NOTHING;

INSERT INTO legal_entities (id, organisation_id, code, name, functional_currency)
VALUES ('ent-demo', 'org-demo', 'DEMO', 'Demo Pvt Ltd', 'INR') ON CONFLICT (id) DO NOTHING;

INSERT INTO security_users (id, organisation_id, external_subject, display_name, email)
VALUES ('usr-admin', 'org-demo', 'admin', 'Demo Admin', 'admin@example.com') ON CONFLICT (id) DO NOTHING;

INSERT INTO security_roles (id, organisation_id, code, name)
VALUES ('role-admin', 'org-demo', 'admin', 'Administrator') ON CONFLICT (id) DO NOTHING;

INSERT INTO user_role_assignments (id, user_id, role_id) VALUES ('ura-1', 'usr-admin', 'role-admin') ON CONFLICT (id) DO NOTHING;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT gen_random_uuid()::text, 'role-admin', p.id
FROM security_permissions p
WHERE NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = 'role-admin' AND rp.permission_id = p.id);
