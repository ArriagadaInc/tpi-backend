"""Inicializa una base PostgreSQL efímera para la suite de CI."""

import psycopg

from app.config.settings import settings

SCHEMA_SQL = """
-- Keep index builds deterministic and avoid parallel maintenance workers in ephemeral
-- test databases (some sandboxes cannot start parallel workers). This only affects
-- maintenance operations such as CREATE INDEX, never query parallelism.
SET max_parallel_maintenance_workers = 0;
SET max_parallel_workers = 0;

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE SCHEMA IF NOT EXISTS tpi;

CREATE TABLE IF NOT EXISTS tpi.catalogo_genero (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    codigo VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    orden_visual INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tpi.catalogo_estado_civil (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    codigo VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    orden_visual INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tpi.catalogo_afp (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    codigo VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    orden_visual INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tpi.personas (
    id_persona UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rut VARCHAR(12) NOT NULL UNIQUE,
    nombre_completo VARCHAR(200) NOT NULL,
    email VARCHAR(150),
    telefono VARCHAR(30),
    fecha_nacimiento DATE,
    genero VARCHAR(30),
    estado_civil VARCHAR(50),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tpi.leads (
    id_lead UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    id_persona UUID NOT NULL REFERENCES tpi.personas(id_persona),
    fecha_ingreso TIMESTAMPTZ NOT NULL,
    afp_actual VARCHAR(80),
    saldo_afp NUMERIC(14, 2),
    comentarios TEXT,
    estado_lead VARCHAR(50) NOT NULL DEFAULT 'nuevo',
    motivo_perdida VARCHAR(50),
    detalle_perdida TEXT,
    prioridad VARCHAR(30),
    origen_lead VARCHAR(100) NOT NULL DEFAULT 'formulario_web',
    fuente_actual VARCHAR(100) NOT NULL DEFAULT 'google_sheets',
    raw_payload JSONB,
    genero_id UUID REFERENCES tpi.catalogo_genero(id),
    estado_civil_id UUID REFERENCES tpi.catalogo_estado_civil(id),
    afp_id UUID REFERENCES tpi.catalogo_afp(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT leads_motivo_perdida_chk CHECK (
        motivo_perdida IS NULL
        OR motivo_perdida IN (
            'no le interesa',
            'no contestó en 14 días',
            'datos erróneos',
            'se arrepintió en el trámite',
            'pidió no ser contactado',
            'otro'
        )
    )
);

CREATE TABLE IF NOT EXISTS tpi.asesores (
    id_asesor UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nombre VARCHAR(150) NOT NULL,
    email VARCHAR(150),
    rol VARCHAR(50) NOT NULL,
    estado_disponibilidad VARCHAR(50) NOT NULL,
    especialidad VARCHAR(100),
    carga_activa INTEGER NOT NULL DEFAULT 0,
    atiende_reuniones BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS asesores_nombre_lower_uq
    ON tpi.asesores (lower(nombre));

CREATE TABLE IF NOT EXISTS tpi.asignaciones (
    id_asignacion UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    id_lead UUID NOT NULL REFERENCES tpi.leads(id_lead),
    id_asesor UUID NOT NULL REFERENCES tpi.asesores(id_asesor),
    fecha_asignacion TIMESTAMPTZ NOT NULL DEFAULT now(),
    asignado_por VARCHAR(150),
    regla_asignacion VARCHAR(100),
    estado_asignacion VARCHAR(50) NOT NULL DEFAULT 'activa',
    observacion TEXT
);

CREATE INDEX IF NOT EXISTS asignaciones_id_lead_idx
    ON tpi.asignaciones (id_lead);

CREATE INDEX IF NOT EXISTS asignaciones_id_asesor_idx
    ON tpi.asignaciones (id_asesor);

CREATE UNIQUE INDEX IF NOT EXISTS asignaciones_one_active_per_lead_uq
    ON tpi.asignaciones (id_lead)
    WHERE estado_asignacion = 'activa';

-- CRM-AGENDA-1-MIGRACION: tpi.citas en su forma final (las columnas originales del DDL de
-- setup_db.py del proyecto tpi-data-pipeline mas las de la migracion 010). La tabla real la
-- crea setup_db.py; aqui se refleja el contrato ampliado para las pruebas de integracion de
-- la agenda. btree_gist se crea mas arriba para la restriccion EXCLUDE.
CREATE TABLE IF NOT EXISTS tpi.citas (
    id_cita UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    id_lead UUID NOT NULL REFERENCES tpi.leads(id_lead),
    id_asesor UUID NOT NULL REFERENCES tpi.asesores(id_asesor),
    fecha_hora TIMESTAMPTZ NOT NULL,
    fecha_hora_fin TIMESTAMPTZ NOT NULL,
    agendada_por_subject TEXT,
    agendada_por_nombre TEXT,
    canal VARCHAR(50) NOT NULL DEFAULT 'Google Meet',
    estado_cita VARCHAR(50) NOT NULL DEFAULT 'agendada',
    link_reunion TEXT,
    nota TEXT,
    motivo_cancelacion TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT citas_fecha_hora_fin_gt_inicio_chk CHECK (fecha_hora_fin > fecha_hora),
    CONSTRAINT citas_estado_cita_check
        CHECK (estado_cita IN ('agendada', 'realizada', 'no_asistio', 'cancelada')),
    CONSTRAINT citas_responsable_no_superposicion_excl
        EXCLUDE USING gist (
            id_asesor WITH =,
            tstzrange(fecha_hora, fecha_hora_fin) WITH &&
        )
        WHERE (estado_cita = 'agendada')
);

CREATE UNIQUE INDEX IF NOT EXISTS citas_one_agendada_per_lead_uq
    ON tpi.citas (id_lead)
    WHERE estado_cita = 'agendada';

CREATE INDEX IF NOT EXISTS citas_fecha_hora_idx
    ON tpi.citas (fecha_hora);

CREATE TABLE IF NOT EXISTS tpi.consentimientos (
    id_consentimiento UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    id_persona UUID NOT NULL REFERENCES tpi.personas(id_persona),
    id_lead UUID REFERENCES tpi.leads(id_lead),
    acepta_terminos BOOLEAN NOT NULL DEFAULT FALSE,
    acepta_politica_privacidad BOOLEAN NOT NULL DEFAULT FALSE,
    fecha_aceptacion TIMESTAMPTZ,
    version_terminos VARCHAR(50),
    version_politica VARCHAR(50),
    ip_origen VARCHAR(80),
    user_agent TEXT,
    finalidad_contacto BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Mirrors the real operational dependency that must block test cleanup.
CREATE TABLE IF NOT EXISTS tpi.auditoria (
    id_auditoria UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    id_usuario UUID,
    id_persona UUID REFERENCES tpi.personas(id_persona),
    id_lead UUID REFERENCES tpi.leads(id_lead),
    accion VARCHAR(100) NOT NULL,
    tabla_afectada VARCHAR(100) NOT NULL,
    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT now(),
    ip_origen VARCHAR(80),
    detalle JSONB
);

-- H3.3.3 read model: sanitized assignment-audit view (mirrors migration 007, without
-- the AWS-DEV preflight/postflight and without the app-role grant, which the real
-- migration grants to tpi_app and the integration tests exercise via a least-privilege
-- reader role).
CREATE OR REPLACE VIEW tpi.v_asignacion_auditoria
WITH (security_barrier = true) AS
SELECT
    a.id_auditoria,
    a.id_lead,
    a.fecha_hora,
    a.detalle->>'actor_subject' AS actor_subject,
    CASE
        WHEN a.detalle->>'id_asesor' ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
            THEN (a.detalle->>'id_asesor')::uuid
        ELSE NULL
    END AS id_asesor,
    a.detalle->>'estado_anterior' AS estado_anterior,
    a.detalle->>'estado_nuevo' AS estado_nuevo
FROM tpi.auditoria a
WHERE a.accion = 'asignacion_lead'
  AND a.tabla_afectada = 'tpi.asignaciones';

REVOKE ALL ON tpi.v_asignacion_auditoria FROM PUBLIC;

-- H3.3.4 read model: sanitized state-change-history view (mirrors migration 008, without
-- the AWS-DEV preflight/postflight and without the app-role grant, which the real
-- migration grants to tpi_app and the integration tests exercise via a least-privilege
-- reader role). The support index is also mirrored so the integration tests can verify
-- the EXPLAIN-justified access path.
CREATE INDEX IF NOT EXISTS auditoria_state_history_idx
    ON tpi.auditoria (accion, tabla_afectada, id_lead, fecha_hora);

CREATE OR REPLACE VIEW tpi.v_historial_estado_lead
WITH (security_barrier = true) AS
SELECT
    a.id_auditoria,
    a.id_lead,
    a.fecha_hora,
    a.detalle->>'actor_subject' AS actor_subject,
    a.detalle->>'estado_anterior' AS estado_anterior,
    a.detalle->>'estado_nuevo' AS estado_nuevo
FROM tpi.auditoria a
WHERE a.accion = 'cambio_estado_lead'
  AND a.tabla_afectada = 'tpi.leads';

REVOKE ALL ON tpi.v_historial_estado_lead FROM PUBLIC;

-- SIM-HISTORIAL-LINEA-TIEMPO read model: sanitized simulation-history view (mirrors migration
-- 009, without the AWS-DEV preflight/postflight and without the app-role grant, which the real
-- migration grants to tpi_app and the integration tests exercise via a least-privilege reader
-- role). Exposes the complete simulation evidence (entradas + resultado) via JSONB columns,
-- plus the root functional metadata, filtered by accion = 'simulacion_renta_vitalicia'.
CREATE OR REPLACE VIEW tpi.v_historial_simulaciones
WITH (security_barrier = true) AS
SELECT
    a.id_auditoria,
    a.id_lead,
    a.fecha_hora,
    a.detalle->>'actor_subject' AS actor_subject,
    a.detalle->>'tipo_escenario' AS tipo_escenario,
    a.detalle->>'version_modelo' AS version_modelo,
    a.detalle->>'codigo_verificacion' AS codigo_verificacion,
    a.detalle->'entradas' AS entradas,
    a.detalle->'resultado' AS resultado
FROM tpi.auditoria a
WHERE a.accion = 'simulacion_renta_vitalicia'
  AND a.tabla_afectada = 'tpi.leads';

REVOKE ALL ON tpi.v_historial_simulaciones FROM PUBLIC;

-- CRM-AGENDA-4-HISTORIAL read model: sanitized agenda-history view (mirrors migration 011,
-- without the AWS-DEV preflight/postflight and without the app-role grant, which the real
-- migration grants to tpi_app and the integration tests exercise via a least-privilege
-- reader role). Exposes the agenda events (cita_agendada, cita_reagendada, cita_cancelada,
-- cita_realizada, cita_no_asistio) filtered by tabla_afectada = 'tpi.citas'.
CREATE OR REPLACE VIEW tpi.v_historial_agenda
WITH (security_barrier = true) AS
SELECT
    a.id_auditoria,
    a.id_lead,
    a.fecha_hora,
    a.accion,
    a.detalle->>'actor_subject' AS actor_subject,
    CASE
        WHEN a.detalle->>'id_cita' ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
            THEN (a.detalle->>'id_cita')::uuid
        ELSE NULL
    END AS id_cita,
    CASE
        WHEN a.detalle->>'responsable_id' ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
            THEN (a.detalle->>'responsable_id')::uuid
        ELSE NULL
    END AS responsable_id,
    a.detalle->>'estado_anterior' AS estado_anterior,
    a.detalle->>'estado_nuevo' AS estado_nuevo,
    (a.detalle->>'fecha_hora_anterior')::timestamptz AS fecha_hora_anterior,
    (a.detalle->>'fecha_hora_nueva')::timestamptz AS fecha_hora_nueva
FROM tpi.auditoria a
WHERE a.accion IN ('cita_agendada', 'cita_reagendada', 'cita_cancelada', 'cita_realizada', 'cita_no_asistio')
  AND a.tabla_afectada = 'tpi.citas';

REVOKE ALL ON tpi.v_historial_agenda FROM PUBLIC;

-- Stores no payload or PII: only a keyed fingerprint and the resulting lead id.
CREATE TABLE IF NOT EXISTS tpi.api_idempotency (
    idempotency_key UUID PRIMARY KEY,
    payload_fingerprint CHAR(64) NOT NULL,
    lead_id UUID REFERENCES tpi.leads(id_lead) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS api_idempotency_expires_at_idx
    ON tpi.api_idempotency (expires_at);

-- CRM-SIM-3-ESTUDIO-MIGRACION: tpi.estudios_pension en su forma final (mirrors migration
-- 012, without the AWS-DEV preflight and without the app-role grant, which the real
-- migration grants to tpi_app and the integration tests exercise via the forward script).
-- Guarda estudios de pension (lead opcional, autor, datos fijos y simulaciones).
CREATE TABLE IF NOT EXISTS tpi.estudios_pension (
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

CREATE INDEX IF NOT EXISTS estudios_pension_id_lead_updated_at_idx
    ON tpi.estudios_pension (id_lead, updated_at DESC)
    WHERE id_lead IS NOT NULL;

CREATE INDEX IF NOT EXISTS estudios_pension_creado_por_sin_lead_idx
    ON tpi.estudios_pension (creado_por_subject, updated_at DESC)
    WHERE id_lead IS NULL;

-- CRM-USUARIOS-1-MIGRACION: tpi.usuarios en su forma final (mirrors migration 013,
-- without the AWS-DEV preflight and without the app-role grant, which the real
-- migration grants to tpi_app and the integration tests exercise via the forward
-- script). Guarda los usuarios del backoffice: usuario unico sin distinguir
-- mayusculas, nombre, huella Argon2id, rol, enlace opcional a asesores, activo,
-- debe_cambiar_clave, autor y fechas. La FK a tpi.asesores no tiene CASCADE (borrar
-- un asesor no borra al usuario).
CREATE TABLE IF NOT EXISTS tpi.usuarios (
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

CREATE UNIQUE INDEX IF NOT EXISTS usuarios_usuario_lower_uq
    ON tpi.usuarios (lower(usuario));

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tpi_assignment_runtime') THEN
        CREATE ROLE tpi_assignment_runtime
            LOGIN
            PASSWORD 'tpi_assignment_runtime_password'
            NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    ELSE
        ALTER ROLE tpi_assignment_runtime
            LOGIN
            PASSWORD 'tpi_assignment_runtime_password'
            NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;

    EXECUTE format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), 'tpi_assignment_runtime');
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO %I', 'tpi', 'tpi_assignment_runtime');
    EXECUTE format('GRANT SELECT ON TABLE %I.%I TO %I', 'tpi', 'asesores', 'tpi_assignment_runtime');
    EXECUTE format('GRANT SELECT, INSERT ON TABLE %I.%I TO %I', 'tpi', 'asignaciones', 'tpi_assignment_runtime');
    EXECUTE format('GRANT INSERT ON TABLE %I.%I TO %I', 'tpi', 'auditoria', 'tpi_assignment_runtime');
    EXECUTE format('GRANT SELECT, UPDATE ON TABLE %I.%I TO %I', 'tpi', 'leads', 'tpi_assignment_runtime');
    EXECUTE format('ALTER ROLE %I IN DATABASE %I SET search_path = %I, public',
        'tpi_assignment_runtime',
        current_database(),
        'tpi'
    );
END
$$;

INSERT INTO tpi.catalogo_genero (codigo, nombre, activo, orden_visual)
VALUES
    ('FEMENINO', 'Femenino', TRUE, 10),
    ('MASCULINO', 'Masculino', TRUE, 20)
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO tpi.catalogo_estado_civil (codigo, nombre, activo, orden_visual)
VALUES
    ('SOLTERO', 'Soltero/a', TRUE, 10),
    ('CASADO', 'Casado/a', TRUE, 20),
    ('DIVORCIADO', 'Divorciado/a', TRUE, 30),
    ('VIUDO', 'Viudo/a', TRUE, 40)
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO tpi.catalogo_afp (codigo, nombre, activo, orden_visual)
VALUES
    ('HABITAT', 'Habitat', TRUE, 10),
    ('CAPITAL', 'Capital', TRUE, 20),
    ('CUPRUM', 'Cuprum', TRUE, 30),
    ('MODELO', 'Modelo', TRUE, 40),
    ('PLANVITAL', 'PlanVital', TRUE, 50),
    ('PROVIDA', 'Provida', TRUE, 60),
    ('UNO', 'Uno', TRUE, 70)
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO tpi.asesores (
    id_asesor,
    nombre,
    email,
    rol,
    estado_disponibilidad,
    especialidad,
    carga_activa,
    created_at
)
VALUES
    ('44444444-4444-4444-4444-444444444441', 'Asesor Demo 1', 'asesor1@example.com', 'asesor', 'activo', 'General', 0, now()),
    ('44444444-4444-4444-4444-444444444442', 'Asesor Demo 2', 'asesor2@example.com', 'asesor', 'activo', 'General', 0, now()),
    ('44444444-4444-4444-4444-444444444443', 'Asesor Demo 3', 'asesor3@example.com', 'asesor', 'activo', 'General', 0, now()),
    ('44444444-4444-4444-4444-444444444444', 'Asesor Demo 4', 'asesor4@example.com', 'asesor', 'activo', 'General', 0, now())
ON CONFLICT (id_asesor) DO NOTHING;
"""


def main() -> None:
    """Crea el esquema mínimo y carga catálogos controlados."""
    with psycopg.connect(settings.get_database_url(), autocommit=True) as conn:
        conn.execute(SCHEMA_SQL)


if __name__ == "__main__":
    main()
