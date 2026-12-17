-- CRM-EMBUDO-1-MIGRACION / migracion 014 rollback: restaura los estados desde la
-- auditoría propia de la migración y elimina las columnas nuevas y su CHECK.
--
-- Idempotente y transaccional. Restaura cada lead convertido a su estado anterior usando
-- los eventos de auditoría de la migración (accion = 'migracion_embudo_estados',
-- tabla_afectada = 'tpi.leads'), limpia motivo_perdida y detalle_perdida, elimina el CHECK
-- leads_motivo_perdida_chk y las dos columnas. Solo restaura leads que siguen en el estado que la migración les dejó
-- (estado_lead = estado_nuevo del evento): si alguien ya los cambió después de migrar, no
-- se pisan. No borra los eventos de auditoría de la migración (la auditoría es append-only
-- y estos eventos documentan la conversión) y no toca el historial
-- accion = 'cambio_estado_lead' ni ninguna otra tabla ni privilegio.
--
-- Aplicar solo tras evaluar el rollback conforme al Harness; nunca de forma automática.

BEGIN;

DO $$
DECLARE
    v_motivo boolean;
    v_detalle boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'tpi' AND table_name = 'leads' AND column_name = 'motivo_perdida'
    ) INTO v_motivo;
    SELECT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'tpi' AND table_name = 'leads' AND column_name = 'detalle_perdida'
    ) INTO v_detalle;

    IF v_motivo AND v_detalle THEN
        -- Restaura el estado anterior desde la auditoría de la migración.
        UPDATE tpi.leads l
           SET estado_lead = a.estado_anterior,
               motivo_perdida = NULL,
               detalle_perdida = NULL
          FROM (
                SELECT DISTINCT ON (id_lead)
                       id_lead,
                       detalle->>'estado_anterior' AS estado_anterior,
                       detalle->>'estado_nuevo' AS estado_nuevo
                  FROM tpi.auditoria
                 WHERE accion = 'migracion_embudo_estados'
                   AND tabla_afectada = 'tpi.leads'
                 ORDER BY id_lead, fecha_hora DESC
               ) a
         WHERE l.id_lead = a.id_lead
           AND l.estado_lead = a.estado_nuevo;

        ALTER TABLE tpi.leads
            DROP CONSTRAINT IF EXISTS leads_motivo_perdida_chk,
            DROP COLUMN IF EXISTS motivo_perdida,
            DROP COLUMN IF EXISTS detalle_perdida;
    END IF;
END
$$;

COMMIT;
