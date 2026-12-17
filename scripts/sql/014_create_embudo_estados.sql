-- CRM-EMBUDO-1-MIGRACION / migracion 014: motivo de pérdida y conversión de los
-- estados actuales al embudo de 8 estados (aprobado por los socios), sin tocar la
-- aplicación.
--
-- Objetivo:
--   Preparar la base para el embudo de 8 estados: agrega a tpi.leads el motivo de
--   pérdida (motivo_perdida) y su detalle opcional (detalle_perdida), y convierte los
--   estados actuales usando solo estados que la aplicación actual ya conoce, para poder
--   aplicarse antes de la tarea que introduce el embudo en la aplicación:
--     sin_contacto   -> asignado
--     ficha_generada -> reunion_realizada
--     no_interesado  -> perdido  (motivo 'no le interesa')
--     datos_erroneos -> perdido  (motivo 'datos erróneos')
--     no_contactado  -> perdido  (motivo 'no contestó en 14 días')
--     perdido        -> perdido  (motivo 'otro')
--
--   Cada conversión queda en tpi.auditoria con una acción propia
--   (migracion_embudo_estados), distinta de 'cambio_estado_lead', para que ni el funnel
--   ni la métrica de «estancado» la cuenten como un movimiento hecho por una persona
--   (ambas leen tpi.v_historial_estado_lead, que solo expone accion = 'cambio_estado_lead').
--
-- Preflight (aborta con mensaje claro):
--   - falta el esquema tpi
--   - falta tpi.leads
--   - falta tpi.leads.estado_lead
--   - falta el rol tpi_app
--
-- Cambios:
--   - ALTER TABLE tpi.leads ADD COLUMN IF NOT EXISTS motivo_perdida VARCHAR(50) (motivo
--     de pérdida; solo aplica a estado_lead = 'perdido') y detalle_perdida TEXT (detalle
--     opcional del motivo).
--   - Conversión de estados + INSERT en tpi.auditoria (accion migracion_embudo_estados,
--     tabla_afectada tpi.leads) dentro de la misma transacción.
--   - Sin privilegios nuevos: tpi_app ya tiene SELECT y UPDATE sobre tpi.leads desde la
--     migración 006, y esos grants de tabla cubren las columnas nuevas. No se toca
--     ningún otro privilegio ni tabla.
--
-- Repetible (idempotente): solo convierte filas que todavía están en un estado legacy;
-- las columnas se agregan con IF NOT EXISTS. Tras la primera aplicación no queda nada
-- por convertir y una segunda corrida no cambia nada.
--
-- CHECK sobre motivo_perdida (idempotente, nombre leads_motivo_perdida_chk): acepta NULL
-- (leads que no están perdidos) o uno de los seis motivos válidos del embudo aprobados por
-- el humano (ver docs/BITACORA.md): 'no le interesa', 'no contestó en 14 días',
-- 'datos erróneos', 'se arrepintió en el trámite', 'pidió no ser contactado', 'otro'.
-- Se usa VARCHAR como estado_lead (sin ENUM ni catálogo): el vocabulario lo gobierna la
-- aplicación; el CHECK fija solo el dominio del motivo de pérdida.
--
-- Este script NO se aplica en AWS RDS DEV en la etapa de desarrollo: su aplicación es
-- change_class D y ocurre en una etapa posterior gestionada por Human Gate (el humano la
-- aplica con tpi_admin).
--
-- Rollback: scripts/sql/014_drop_embudo_estados.sql
-- Vista previa (solo lectura): scripts/sql/014_preview_embudo_estados.sql

BEGIN;

DO $$
DECLARE
    v_schema boolean;
    v_leads boolean;
    v_estado boolean;
    v_role boolean;
BEGIN
    SELECT to_regnamespace('tpi') IS NOT NULL INTO v_schema;
    IF NOT v_schema THEN
        RAISE EXCEPTION '014 preflight failed: falta el esquema tpi';
    END IF;

    SELECT to_regclass('tpi.leads') IS NOT NULL INTO v_leads;
    IF NOT v_leads THEN
        RAISE EXCEPTION '014 preflight failed: falta tpi.leads';
    END IF;

    SELECT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'tpi'
          AND table_name = 'leads'
          AND column_name = 'estado_lead'
    ) INTO v_estado;
    IF NOT v_estado THEN
        RAISE EXCEPTION '014 preflight failed: falta tpi.leads.estado_lead';
    END IF;

    SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tpi_app') INTO v_role;
    IF NOT v_role THEN
        RAISE EXCEPTION '014 preflight failed: falta el rol tpi_app';
    END IF;
END
$$;

ALTER TABLE tpi.leads
    ADD COLUMN IF NOT EXISTS motivo_perdida VARCHAR(50),
    ADD COLUMN IF NOT EXISTS detalle_perdida TEXT;

COMMENT ON COLUMN tpi.leads.motivo_perdida IS
    'Motivo de pérdida del lead (embudo de 8 estados). Solo aplica cuando estado_lead es perdido.';
COMMENT ON COLUMN tpi.leads.detalle_perdida IS
    'Detalle opcional del motivo de pérdida (texto libre).';

-- CHECK idempotente sobre motivo_perdida (resuelve R2, ver docs/BITACORA.md): acepta NULL
-- (leads que no están perdidos) o uno de los seis motivos válidos del embudo. El guard por
-- pg_constraint lo hace repetible: una segunda corrida no falla por intentar duplicarlo.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'leads_motivo_perdida_chk'
          AND conrelid = 'tpi.leads'::regclass
    ) THEN
        ALTER TABLE tpi.leads
            ADD CONSTRAINT leads_motivo_perdida_chk CHECK (
                motivo_perdida IS NULL
                OR motivo_perdida IN (
                    'no le interesa',
                    'no contestó en 14 días',
                    'datos erróneos',
                    'se arrepintió en el trámite',
                    'pidió no ser contactado',
                    'otro'
                )
            );
    END IF;
END
$$;

-- Conversiones. Cada UPDATE se acompaña de su INSERT en tpi.auditoria en la misma
-- transacción. El orden importa: la regla 'perdido -> perdido' va al final para no pisar
-- los motivos que asignan las conversiones de no_interesado/datos_erroneos/no_contactado.

WITH convertidos AS (
    UPDATE tpi.leads
       SET estado_lead = 'asignado'
     WHERE estado_lead = 'sin_contacto'
    RETURNING id_lead, id_persona
)
INSERT INTO tpi.auditoria (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
SELECT NULL, id_persona, id_lead, 'migracion_embudo_estados', 'tpi.leads',
       jsonb_build_object(
           'actor_subject', 'migracion:embudo_estados',
           'estado_anterior', 'sin_contacto',
           'estado_nuevo', 'asignado'
       )
FROM convertidos;

WITH convertidos AS (
    UPDATE tpi.leads
       SET estado_lead = 'reunion_realizada'
     WHERE estado_lead = 'ficha_generada'
    RETURNING id_lead, id_persona
)
INSERT INTO tpi.auditoria (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
SELECT NULL, id_persona, id_lead, 'migracion_embudo_estados', 'tpi.leads',
       jsonb_build_object(
           'actor_subject', 'migracion:embudo_estados',
           'estado_anterior', 'ficha_generada',
           'estado_nuevo', 'reunion_realizada'
       )
FROM convertidos;

WITH convertidos AS (
    UPDATE tpi.leads
       SET estado_lead = 'perdido', motivo_perdida = 'no le interesa'
     WHERE estado_lead = 'no_interesado'
    RETURNING id_lead, id_persona
)
INSERT INTO tpi.auditoria (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
SELECT NULL, id_persona, id_lead, 'migracion_embudo_estados', 'tpi.leads',
       jsonb_build_object(
           'actor_subject', 'migracion:embudo_estados',
           'estado_anterior', 'no_interesado',
           'estado_nuevo', 'perdido',
           'motivo_perdida', 'no le interesa'
       )
FROM convertidos;

WITH convertidos AS (
    UPDATE tpi.leads
       SET estado_lead = 'perdido', motivo_perdida = 'datos erróneos'
     WHERE estado_lead = 'datos_erroneos'
    RETURNING id_lead, id_persona
)
INSERT INTO tpi.auditoria (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
SELECT NULL, id_persona, id_lead, 'migracion_embudo_estados', 'tpi.leads',
       jsonb_build_object(
           'actor_subject', 'migracion:embudo_estados',
           'estado_anterior', 'datos_erroneos',
           'estado_nuevo', 'perdido',
           'motivo_perdida', 'datos erróneos'
       )
FROM convertidos;

WITH convertidos AS (
    UPDATE tpi.leads
       SET estado_lead = 'perdido', motivo_perdida = 'no contestó en 14 días'
     WHERE estado_lead = 'no_contactado'
    RETURNING id_lead, id_persona
)
INSERT INTO tpi.auditoria (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
SELECT NULL, id_persona, id_lead, 'migracion_embudo_estados', 'tpi.leads',
       jsonb_build_object(
           'actor_subject', 'migracion:embudo_estados',
           'estado_anterior', 'no_contactado',
           'estado_nuevo', 'perdido',
           'motivo_perdida', 'no contestó en 14 días'
       )
FROM convertidos;

-- Leads que ya estaban en 'perdido' antes de la migración: solo se les asigna el motivo
-- 'otro' (sin cambio de estado). Va al final y solo toca filas sin motivo, para no pisar
-- los motivos de las conversiones anteriores.
WITH convertidos AS (
    UPDATE tpi.leads
       SET motivo_perdida = 'otro'
     WHERE estado_lead = 'perdido'
       AND motivo_perdida IS NULL
    RETURNING id_lead, id_persona
)
INSERT INTO tpi.auditoria (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
SELECT NULL, id_persona, id_lead, 'migracion_embudo_estados', 'tpi.leads',
       jsonb_build_object(
           'actor_subject', 'migracion:embudo_estados',
           'estado_anterior', 'perdido',
           'estado_nuevo', 'perdido',
           'motivo_perdida', 'otro'
       )
FROM convertidos;

COMMIT;
