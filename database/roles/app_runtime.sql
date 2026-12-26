-- Run as a database administrator after applying the schema migration.
-- app_runtime remains non-owner, non-superuser and non-BYPASSRLS.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
        CREATE ROLE app_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOBYPASSRLS;
    END IF;
END
$$;

ALTER ROLE app_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
GRANT USAGE ON SCHEMA public TO app_runtime;

GRANT SELECT, INSERT, UPDATE ON users, verified_identities, user_credentials, auth_sessions
    TO app_runtime;
GRANT SELECT ON tenants, memberships TO app_runtime;
GRANT INSERT, UPDATE ON memberships TO app_runtime;
GRANT UPDATE ON tenants TO app_runtime;

-- Do not grant DELETE, TRUNCATE, DDL, role-management or ownership privileges.


-- Account proof tokens are operator-issued; runtime may only read and consume them.
GRANT SELECT, UPDATE ON auth_proofs TO app_runtime;
-- HMAC digests only: raw email addresses and source IPs are not stored.
GRANT SELECT, INSERT, UPDATE ON auth_rate_limits TO app_runtime;
