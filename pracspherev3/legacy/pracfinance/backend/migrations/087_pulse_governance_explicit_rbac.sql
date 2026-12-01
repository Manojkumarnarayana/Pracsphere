BEGIN;

INSERT INTO security_permissions (id, code, name) VALUES
    ('perm-pulse-governance-view', 'pulse.governance.view', 'View PracPulse governance cases'),
    ('perm-pulse-governance-operate', 'pulse.governance.operate', 'Operate PracPulse governance cases'),
    ('perm-pulse-governance-decide', 'pulse.governance.decide', 'Approve and decide PracPulse governance cases')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

-- One-release compatibility grant mapping from the legacy broad permissions.
-- Existing pulse viewers/managers retain equivalent governance capability.
INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = CASE source.code
    WHEN 'pulse.view' THEN 'pulse.governance.view'
    WHEN 'pulse.manage' THEN 'pulse.governance.operate'
    WHEN 'close.approve' THEN 'pulse.governance.decide'
END
WHERE source.code IN ('pulse.view', 'pulse.manage', 'close.approve')
ON CONFLICT (role_id, permission_id) DO NOTHING;

COMMIT;
