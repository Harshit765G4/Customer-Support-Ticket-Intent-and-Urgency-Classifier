-- LOCAL DEVELOPMENT ONLY. Run with local PostgreSQL trust auth and loopback binding.
-- Production must provision a unique LOGIN role using a secret manager; do not reuse
-- this no-password local account in any deployed environment.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'supportiq_app') THEN
        CREATE ROLE supportiq_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOBYPASSRLS;
    END IF;
END
$$;

ALTER ROLE supportiq_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT NOBYPASSRLS;
GRANT app_runtime TO supportiq_app;
