-- Tu Pension Inteligente backoffice
-- Least-privilege role for application access to PostgreSQL / Amazon RDS.
--
-- Usage:
--   1. Connect with psql as an administrative role such as tpi_admin:
--        psql -h <rds-endpoint> -p 5432 -U tpi_admin -d tpi -W
--   2. Inside psql, run:
--        \set ON_ERROR_STOP on
--        \i scripts/sql/001_create_tpi_app_role.sql
--   3. Set or rotate the password interactively after the grants:
--        \password tpi_app
--
-- The target role name can be overridden with `psql -v app_role=<name>`
-- (defaults to tpi_app). The grants to the database are applied to the
-- connected database, never to a hard-coded name.
--
-- Notes:
-- - This script aligns with the state validated manually against Amazon RDS on
--   2026-08-07.
-- - It must run both on first creation and on a second run, executed by an
--   administrator with CREATEROLE but WITHOUT superuser (such as tpi_admin in
--   RDS). psql does not substitute :'app_role' inside a DO $$ block, so the
--   role name is passed server-side through a custom GUC instead; and ALTER ROLE
--   must not mention SUPERUSER/NOSUPERUSER, which only a superuser may set (this
--   used to fail on the second run with "permission denied to alter role").
-- - Never commit a real password in this file, shell history, or versioned docs.

-- Default the role name only when the caller did not pass `-v app_role=...`.
\if :{?app_role}
\else
\set app_role tpi_app
\endif

-- Pass the role name to the server side safely. psql substitutes :'app_role'
-- here (outside any DO $$), and the server reads it back with current_setting(),
-- so the identifier is only used via %I (no injection).
SELECT set_config('tpi.migration.app_role', :'app_role', false);

DO $$
DECLARE
    target_role text := current_setting('tpi.migration.app_role');
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = target_role) THEN
        EXECUTE format(
            'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT',
            target_role
        );
    ELSE
        -- Never touch a superuser from a non-superuser administrator: fail closed.
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = target_role AND rolsuper) THEN
            RAISE EXCEPTION
                '001 preflight failed: el rol % ya existe y es superusuario; rechace y corrija antes de continuar',
                target_role;
        END IF;

        -- Second run: ALTER ROLE must not mention SUPERUSER/NOSUPERUSER, which
        -- only a superuser may set.
        EXECUTE format(
            'ALTER ROLE %I LOGIN NOCREATEDB NOCREATEROLE NOINHERIT',
            target_role
        );
    END IF;
END
$$;

COMMENT ON ROLE :"app_role" IS
    'Least-privilege application role for Tu Pension Inteligente backoffice';

-- CONNECT is granted on the connected database, not on a hard-coded name.
DO $$
DECLARE
    target_role text := current_setting('tpi.migration.app_role');
BEGIN
    EXECUTE format(
        'GRANT CONNECT ON DATABASE %I TO %I',
        current_database(),
        target_role
    );
END
$$;

GRANT USAGE ON SCHEMA tpi TO :"app_role";

GRANT SELECT ON TABLE
    tpi.catalogo_afp,
    tpi.catalogo_genero,
    tpi.catalogo_estado_civil,
    tpi.asesores
TO :"app_role";

-- H3.3 minimum bootstrap contract:
-- - read-only advisors
-- - create/read assignments for initial assignment flow
-- - append-only audit trail
GRANT SELECT, INSERT, UPDATE ON TABLE
    tpi.personas,
    tpi.leads,
    tpi.consentimientos
TO :"app_role";

GRANT SELECT, INSERT ON TABLE
    tpi.asignaciones
TO :"app_role";

GRANT INSERT ON TABLE
    tpi.auditoria
TO :"app_role";

DO $$
DECLARE
    target_role text := current_setting('tpi.migration.app_role');
BEGIN
    -- search_path is a list of schemas: build it as two separate identifiers,
    -- never as a single quoted literal ('tpi, public' would become ONE identifier
    -- named "tpi, public", a schema that does not exist).
    EXECUTE format(
        'ALTER ROLE %I IN DATABASE %I SET search_path = %I, %I',
        target_role,
        current_database(),
        'tpi',
        'public'
    );
END
$$;

-- Current validated schema state:
-- - tpi_app does not receive DELETE.
-- - Schema tpi currently has no sequences.
-- - This script does not grant default privileges for future tables or sequences.
--   If the schema evolves, add only the explicit grants required by reviewed app code.
