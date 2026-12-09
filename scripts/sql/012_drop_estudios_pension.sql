-- CRM-SIM-3-ESTUDIO-MIGRACION / migracion 012 rollback: revoca privilegios y elimina
-- indices y la tabla tpi.estudios_pension.
--
-- Idempotente y transaccional: solo actua si la tabla existe. Aborta con un mensaje claro
-- si tpi.estudios_pension tiene filas (para no perder estudios; el humano decide antes).
-- Revoca unicamente los privilegios de tpi_app creados por el forward y elimina los indices
-- y la tabla. No toca ninguna otra tabla ni los privilegios de tpi_app sobre tpi.auditoria,
-- tpi.leads u otras.
--
-- Aplicar solo tras evaluar el rollback conforme al Harness (aws-failure-analysis y
-- rollback_authorization); nunca de forma automatica ni por eliminacion directa.

BEGIN;

DO $$
DECLARE
    v_table boolean;
    v_filas bigint;
BEGIN
    SELECT to_regclass('tpi.estudios_pension') IS NOT NULL INTO v_table;
    IF NOT v_table THEN
        RETURN;  -- idempotente: no hay nada que revertir
    END IF;

    SELECT count(*) INTO v_filas FROM tpi.estudios_pension;
    IF v_filas > 0 THEN
        RAISE EXCEPTION
            '012 rollback failed: tpi.estudios_pension tiene % filas; la reversa no se aplica para no perder estudios',
            v_filas;
    END IF;

    EXECUTE 'REVOKE ALL ON tpi.estudios_pension FROM tpi_app';
    EXECUTE 'REVOKE ALL ON tpi.estudios_pension FROM PUBLIC';
    EXECUTE 'DROP INDEX IF EXISTS tpi.estudios_pension_id_lead_updated_at_idx';
    EXECUTE 'DROP INDEX IF EXISTS tpi.estudios_pension_creado_por_sin_lead_idx';
    EXECUTE 'DROP TABLE tpi.estudios_pension';
END
$$;

COMMIT;
