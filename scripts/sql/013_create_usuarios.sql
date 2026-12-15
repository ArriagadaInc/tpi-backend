-- CRM-USUARIOS-1-MIGRACION / migracion 013: crear tpi.usuarios para administrar
-- los usuarios del CRM (backoffice) desde la aplicacion.
--
-- Objetivo:
--   Guardar los usuarios del backoffice que hoy viven en la configuracion de
--   autenticacion (AUTH_USERS_JSON): su nombre de usuario (unico sin distinguir
--   mayusculas), su nombre visible, la huella Argon2id de su clave, su rol, el enlace
--   opcional a tpi.asesores (solo para los roles de cartera advisor/coordinator, que
--   hoy traen advisor_id en la configuracion), la marca de activo, la marca de
--   "debe cambiar clave" y la trazabilidad de autor y fechas. La carga real de los
--   usuarios la hace el humano con scripts/load_usuarios.py (conserva la huella tal
--   cual, sin claves en texto y sin duplicar). La tabla NO sustituye a
--   AUTH_USERS_JSON en esta tarea: la aplicacion sigue autenticando igual; el modulo
--   que la use llega en la tarea siguiente.
--
-- Preflight (aborta con mensaje claro):
--   - falta el esquema tpi
--   - falta tpi.asesores (la FK id_asesor y los privilegios de asesores dependen de ella)
--   - falta el rol tpi_app
--   - tpi.usuarios ya existe
--
-- Cambios:
--   - CREATE TABLE tpi.usuarios con:
--       id_usuario UUID PK DEFAULT gen_random_uuid() (pgcrypto ya lo provee tpi.leads);
--       usuario VARCHAR(150) NOT NULL (unico sin distinguir mayusculas: indice
--       UNIQUE sobre lower(usuario), el mismo patron que asesores_nombre_lower_uq);
--       nombre VARCHAR(200) NOT NULL (nombre visible);
--       password_hash TEXT NOT NULL (huella Argon2id; nunca la clave en texto);
--       rol VARCHAR(50) NOT NULL con CHECK de los 9 roles que hoy acepta la aplicacion
--       (app/auth/models.py y app/auth/simple_dev.py): tester, admin, advisor,
--       coordinator, executive, operations, readonly, ceo, cto;
--       id_asesor UUID NULL con FK a tpi.asesores(id_asesor) (enlace opcional de
--       cartera; sin CASCADE: borrar un asesor no borra al usuario);
--       activo BOOLEAN NOT NULL DEFAULT true;
--       debe_cambiar_clave BOOLEAN NOT NULL DEFAULT false;
--       creado_por VARCHAR(150) NOT NULL (quien cargo la fila; sin FK);
--       created_at y updated_at TIMESTAMPTZ NOT NULL DEFAULT now().
--   - Indice UNIQUE usuarios_usuario_lower_uq ON tpi.usuarios (lower(usuario)).
--   - COMMENT ON TABLE que indica que contiene la huella de la clave (sensible).
--   - Privilegios: REVOKE ALL FROM PUBLIC; GRANT SELECT, INSERT, UPDATE a tpi_app
--     solo sobre esta tabla (sin DELETE). Ademas, para que los Socios puedan crear y
--     desactivar asesores desde la aplicacion, GRANT INSERT, UPDATE sobre tpi.asesores
--     (se suma al SELECT que ya tiene tpi_app desde 006; sigue sin DELETE). No se
--     tocan los privilegios de tpi_app sobre tpi.leads, tpi.asignaciones,
--     tpi.auditoria ni ninguna otra tabla.
--
-- Este script NO se aplica en AWS RDS DEV en la etapa de desarrollo: su aplicacion es
-- change_class D y ocurre en una etapa posterior gestionada por Human Gate (el humano la
-- aplica con tpi_admin). La carga de usuarios tampoco la corre el Harness.
--
-- Rollback: scripts/sql/013_drop_usuarios.sql

BEGIN;

DO $$
DECLARE
    v_schema boolean;
    v_asesores boolean;
    v_role boolean;
    v_table boolean;
BEGIN
    SELECT to_regnamespace('tpi') IS NOT NULL INTO v_schema;
    IF NOT v_schema THEN
        RAISE EXCEPTION '013 preflight failed: falta el esquema tpi';
    END IF;

    SELECT to_regclass('tpi.asesores') IS NOT NULL INTO v_asesores;
    IF NOT v_asesores THEN
        RAISE EXCEPTION '013 preflight failed: falta tpi.asesores';
    END IF;

    SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tpi_app') INTO v_role;
    IF NOT v_role THEN
        RAISE EXCEPTION '013 preflight failed: falta el rol tpi_app';
    END IF;

    SELECT to_regclass('tpi.usuarios') IS NOT NULL INTO v_table;
    IF v_table THEN
        RAISE EXCEPTION '013 preflight failed: tpi.usuarios ya existe';
    END IF;
END
$$;

CREATE TABLE tpi.usuarios (
    id_usuario UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario VARCHAR(150) NOT NULL,
    nombre VARCHAR(200) NOT NULL,
    password_hash TEXT NOT NULL,
    rol VARCHAR(50) NOT NULL,
    id_asesor UUID REFERENCES tpi.asesores(id_asesor),
    activo BOOLEAN NOT NULL DEFAULT true,
    debe_cambiar_clave BOOLEAN NOT NULL DEFAULT false,
    creado_por VARCHAR(150) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT usuarios_rol_chk CHECK (
        rol IN (
            'tester',
            'admin',
            'advisor',
            'coordinator',
            'executive',
            'operations',
            'readonly',
            'ceo',
            'cto'
        )
    )
);

-- usuario unico sin distinguir mayusculas (mismo patron que asesores_nombre_lower_uq).
CREATE UNIQUE INDEX usuarios_usuario_lower_uq
    ON tpi.usuarios (lower(usuario));

COMMENT ON TABLE tpi.usuarios IS
    'Usuarios del backoffice (CRM). CONTIENE DATOS SENSIBLES: huella Argon2id de la clave (password_hash).';

-- Privilegios: REVOKE ALL a PUBLIC y GRANT SELECT, INSERT, UPDATE solo a tpi_app
-- sobre esta tabla (sin DELETE: los usuarios se desactivan con activo = false, no se borran).
REVOKE ALL ON tpi.usuarios FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE ON tpi.usuarios TO tpi_app;

-- Crear y desactivar asesores (los Socios): suma INSERT y UPDATE al SELECT que tpi_app
-- ya tiene sobre tpi.asesores desde 006. Sigue sin DELETE y sin cambios en otras tablas.
GRANT INSERT, UPDATE ON tpi.asesores TO tpi_app;

COMMIT;
