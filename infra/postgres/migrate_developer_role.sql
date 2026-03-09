-- ═══════════════════════════════════════════════════════════════════
-- Migration: Add developer role + MANAGE_AREAS permission
-- Run against the RUNNING database to apply changes without a reset.
-- Usage:
--   docker compose exec postgres psql -U opex360 -d opex360 -f /docker-entrypoint-initdb.d/migrate_developer_role.sql
-- Or pipe in:
--   docker compose exec -T postgres psql -U opex360 -d opex360 < infra/postgres/migrate_developer_role.sql
-- ═══════════════════════════════════════════════════════════════════

BEGIN;

-- 1. Add developer role (idempotent)
INSERT INTO roles (name)
VALUES ('developer')
ON CONFLICT (name) DO NOTHING;

-- 2. Add MANAGE_AREAS permission (idempotent)
INSERT INTO permissions (code)
VALUES ('MANAGE_AREAS')
ON CONFLICT (code) DO NOTHING;

-- 3. Give developer ALL permissions
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r CROSS JOIN permissions p
WHERE r.name = 'developer'
ON CONFLICT DO NOTHING;

-- 4. Remove MANAGE_AREAS from admin (admin cannot manage developer-level config)
DELETE FROM role_permissions
WHERE role_id = (SELECT id FROM roles WHERE name = 'admin')
  AND permission_id = (SELECT id FROM permissions WHERE code = 'MANAGE_AREAS');

-- 5. Seed the developer user (password: D3v3l0p3r@Vibra!)
-- bcrypt hash of 'D3v3l0p3r@Vibra!' (rounds=12)
INSERT INTO users (email, password_hash, full_name, is_active, email_verified)
VALUES (
    'developer@vibra360.com',
    '$2b$12$J4tuUqJwuByO/Yuci.3AM.mJqBLH/SfXrUZPtMJmnOpeaoUZlXDca',
    'Platform Developer',
    TRUE,
    TRUE
)
ON CONFLICT (email) DO NOTHING;

-- 6. Assign developer role to developer user
INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM users u, roles r
WHERE u.email = 'developer@vibra360.com' AND r.name = 'developer'
ON CONFLICT DO NOTHING;

-- 7. Add developer to default organization
INSERT INTO user_organizations (user_id, organization_id)
SELECT u.id, o.id
FROM users u, organizations o
WHERE u.email = 'developer@vibra360.com'
ON CONFLICT DO NOTHING;

-- 8. Grant all existing non-developer users access to all existing machines
--    (backward compatibility: Area Train 1 machines already loaded)
INSERT INTO user_asset_access (user_id, asset_id)
SELECT u.id, a.id
FROM users u
CROSS JOIN assets a
WHERE a.asset_type = 'machine'
  AND u.is_active = TRUE
  AND NOT EXISTS (
      SELECT 1 FROM user_roles ur
      JOIN roles r ON ur.role_id = r.id
      WHERE ur.user_id = u.id AND r.name = 'developer'
  )
ON CONFLICT DO NOTHING;

COMMIT;

-- Verify
SELECT r.name, COUNT(rp.permission_id) AS perm_count
FROM roles r
LEFT JOIN role_permissions rp ON r.id = rp.role_id
GROUP BY r.name
ORDER BY perm_count DESC;

SELECT u.email, r.name AS role FROM users u
JOIN user_roles ur ON u.id = ur.user_id
JOIN roles r ON ur.role_id = r.id
ORDER BY u.email;
