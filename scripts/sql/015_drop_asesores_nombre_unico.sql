-- CRM-BD-AMBIENTE-NUEVO-1 / migracion 015 rollback: elimina el indice
-- tpi.ux_asesores_nombre.
--
-- ADVERTENCIA: en DEV el indice unico sobre lower(nombre) ya existia antes de la
-- 015 (con el nombre ux_asesores_nombre). Este script elimina SOLO ese indice y
-- advierte que en DEV existia antes de la 015; no toca ninguna otra tabla,
-- indice ni privilegio.
--
-- Idempotente y transaccional: si el indice no existe, no hace nada.
--
-- Aplicar solo tras evaluar el rollback conforme al Harness; nunca de forma
-- automatica.

BEGIN;

DO $$
DECLARE
    v_idx boolean;
BEGIN
    SELECT to_regclass('tpi.ux_asesores_nombre') IS NOT NULL INTO v_idx;
    IF NOT v_idx THEN
        RETURN;  -- idempotente: no hay nada que revertir
    END IF;

    RAISE WARNING
        '015 rollback: eliminando tpi.ux_asesores_nombre; en DEV este indice existia antes de la 015';
    DROP INDEX tpi.ux_asesores_nombre;
END
$$;

COMMIT;
