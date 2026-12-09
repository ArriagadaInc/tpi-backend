-- CRM-SIM-3-ESTUDIO-MIGRACION / migracion 012: crear tpi.estudios_pension para guardar
-- estudios de pension de forma indefinida (con historial de estudios).
--
-- Objetivo:
--   Guardar un estudio de pension completo: un lead opcional (o un cliente sin lead),
--   el autor del estudio (subject de inicio de sesion y nombre visible, sin FK, como
--   agendada_por_subject de tpi.citas), los datos fijos y las simulaciones (JSONB con
--   CHECK de forma y tamano) y las fechas de creacion y actualizacion. Un estudio vive
--   hasta que alguien lo elimine: por eso tpi_app recibe DELETE solo sobre esta tabla.
--
-- Preflight (aborta con mensaje claro):
--   - falta el esquema tpi
--   - falta tpi.leads
--   - falta el rol tpi_app
--   - tpi.estudios_pension ya existe
--
-- Cambios:
--   - CREATE TABLE tpi.estudios_pension con:
--       id_estudio UUID PK DEFAULT gen_random_uuid() (gen_random_uuid lo provee pgcrypto,
--       que ya exige tpi.leads);
--       id_lead UUID NULL con FK a tpi.leads(id_lead) ON DELETE CASCADE (los datos
--       personales del estudio no sobreviven al lead; es la UNICA FK del esquema con
--       CASCADE y se documenta como decision);
--       creado_por_subject TEXT NOT NULL (CHECK de 1 a 150 caracteres, sin FK);
--       creado_por_nombre TEXT NULL (hasta 150);
--       actualizado_por_subject TEXT NULL;
--       nombre_cliente VARCHAR(120) NULL (CHECK que lo exige NULL cuando id_lead no es
--       NULL: el nombre de un lead sale de tpi.personas y no se copia);
--       datos_fijos JSONB NOT NULL (CHECK de objeto y tamano de texto <= 8192 bytes);
--       simulaciones JSONB NOT NULL (CHECK de arreglo, de 1 a 10 elementos y tamano de
--       texto <= 8192 bytes);
--       version_esquema SMALLINT NOT NULL DEFAULT 1;
--       created_at y updated_at TIMESTAMPTZ NOT NULL DEFAULT now().
--   - Indices: (id_lead, updated_at DESC) donde id_lead no es NULL, y
--     (creado_por_subject, updated_at DESC) donde id_lead es NULL.
--   - COMMENT ON TABLE que indica que contiene datos personales.
--   - Privilegios: REVOKE ALL FROM PUBLIC y GRANT SELECT, INSERT, UPDATE, DELETE a
--     tpi_app solo sobre esta tabla (es el primer DELETE concedido por diseno a tpi_app
--     sobre una tabla nueva: el estudio dura hasta que alguien lo elimine). No toca los
--     privilegios de tpi_app sobre tpi.auditoria, tpi.leads ni ninguna otra tabla.
--
-- Este script NO se aplica en AWS RDS DEV en la etapa de desarrollo: su aplicacion es
-- change_class D y ocurre en una etapa posterior gestionada por Human Gate (el humano la
-- aplica con tpi_admin).
--
-- Rollback: scripts/sql/012_drop_estudios_pension.sql

BEGIN;

DO $$
DECLARE
    v_schema boolean;
    v_leads boolean;
    v_role boolean;
    v_table boolean;
BEGIN
    SELECT to_regnamespace('tpi') IS NOT NULL INTO v_schema;
    IF NOT v_schema THEN
        RAISE EXCEPTION '012 preflight failed: falta el esquema tpi';
    END IF;

    SELECT to_regclass('tpi.leads') IS NOT NULL INTO v_leads;
    IF NOT v_leads THEN
        RAISE EXCEPTION '012 preflight failed: falta tpi.leads';
    END IF;

    SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tpi_app') INTO v_role;
    IF NOT v_role THEN
        RAISE EXCEPTION '012 preflight failed: falta el rol tpi_app';
    END IF;

    SELECT to_regclass('tpi.estudios_pension') IS NOT NULL INTO v_table;
    IF v_table THEN
        RAISE EXCEPTION '012 preflight failed: tpi.estudios_pension ya existe';
    END IF;
END
$$;

CREATE TABLE tpi.estudios_pension (
    id_estudio UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    id_lead UUID REFERENCES tpi.leads(id_lead) ON DELETE CASCADE,
    creado_por_subject TEXT NOT NULL,
    creado_por_nombre TEXT,
    actualizado_por_subject TEXT,
    nombre_cliente VARCHAR(120),
    datos_fijos JSONB NOT NULL,
    simulaciones JSONB NOT NULL,
    version_esquema SMALLINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT estudios_pension_creado_por_subject_chk
        CHECK (char_length(creado_por_subject) BETWEEN 1 AND 150),
    CONSTRAINT estudios_pension_creado_por_nombre_chk
        CHECK (creado_por_nombre IS NULL OR char_length(creado_por_nombre) <= 150),
    CONSTRAINT estudios_pension_nombre_solo_sin_lead_chk
        CHECK (id_lead IS NULL OR nombre_cliente IS NULL),
    CONSTRAINT estudios_pension_datos_fijos_chk
        CHECK (
            jsonb_typeof(datos_fijos) = 'object'
            AND octet_length(datos_fijos::text) <= 8192
        ),
    CONSTRAINT estudios_pension_simulaciones_chk
        CHECK (
            CASE
                WHEN jsonb_typeof(simulaciones) = 'array'
                    THEN jsonb_array_length(simulaciones) BETWEEN 1 AND 10
                         AND octet_length(simulaciones::text) <= 8192
                ELSE FALSE
            END
        )
);

-- Lectura de los estudios de un lead, del mas reciente al mas viejo.
CREATE INDEX estudios_pension_id_lead_updated_at_idx
    ON tpi.estudios_pension (id_lead, updated_at DESC)
    WHERE id_lead IS NOT NULL;

-- Lectura de los estudios sin lead de un autor, del mas reciente al mas viejo.
CREATE INDEX estudios_pension_creado_por_sin_lead_idx
    ON tpi.estudios_pension (creado_por_subject, updated_at DESC)
    WHERE id_lead IS NULL;

COMMENT ON TABLE tpi.estudios_pension IS
    'Estudios de pension guardados. CONTIENE DATOS PERSONALES: sexo y fechas de nacimiento del cliente y su familia, saldo y, sin lead, el nombre del cliente.';

-- Privilegios: REVOKE ALL a PUBLIC y GRANT SELECT, INSERT, UPDATE, DELETE solo a tpi_app
-- sobre esta tabla. No se tocan los privilegios de tpi_app sobre tpi.auditoria, tpi.leads
-- ni ninguna otra tabla.
REVOKE ALL ON tpi.estudios_pension FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON tpi.estudios_pension TO tpi_app;

COMMIT;
