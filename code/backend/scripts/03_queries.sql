-- =============================================================================
-- FAI Monitoring — requêtes d'inspection
--   psql -U postgres -d dsi_infra -f scripts/03_queries.sql
-- =============================================================================

SELECT id, email, full_name, role, is_active, last_login_at
FROM users
ORDER BY id;

SELECT role, count(*) AS comptes
FROM users
GROUP BY role;

SELECT count(*) AS sessions_actives
FROM refresh_tokens
WHERE revoked_at IS NULL AND expires_at > now();

SELECT date_trunc('day', created_at) AS jour, count(*) AS inscriptions
FROM users
GROUP BY jour
ORDER BY jour DESC;
