-- CRM-USUARIOS-1-MIGRACION / migracion 013 rollback: revoca privilegios y elimina
-- el indice y la tabla tpi.usuarios, y revoca INSERT/UPDATE sobre tpi.asesores.
--
-- Idempotente y transaccional: solo actua si la tabla existe. Aborta con un mensaje
-- claro si tpi.usuarios tiene filas (para no perder usuarios; el humano decide antes:
-- los usuarios cargados se pueden regenerar desde la configuracion, pero la reversa no
-- los borra sola). Revoca unicamente los privilegios creados por el forward
-- (SELECT/INSERT/UPDATE sobre tpi.usuarios e INSERT/UPDATE sobre tpi.asesores) y
-- elimina el indice y la tabla. No toca ninguna otra tabla ni los privilegios de
-- tpi_app sobre tpi.leads, tpi.asignaciones, tpi.auditoria u otras.
--
-- Aplicar solo tras evaluar el rollback conforme al Harness (aws-failure-analysis y
-- rollback_authorization); nunca de forma automatica ni por eliminacion directa.

BEGIN;

DO $$
DECLARE
    v_table boolean;
    v_filas bigint;
BEGIN
    SELECT to_regclass('tpi.usuarios') IS NOT NULL INTO v_table;
    IF NOT v_table THEN
        RETURN;  -- idempotente: no hay nada que revertir
    END IF;

    SELECT count(*) INTO v_filas FROM tpi.usuarios;
    IF v_filas > 0 THEN
        RAISE EXCEPTION
            '013 rollback failed: tpi.usuarios tiene % filas; la reversa no se aplica para no perder usuarios',
            v_filas;
    END IF;

    EXECUTE 'REVOKE ALL ON tpi.usuarios FROM tpi_app';
    EXECUTE 'REVOKE ALL ON tpi.usuarios FROM PUBLIC';
    EXECUTE 'REVOKE INSERT, UPDATE ON tpi.asesores FROM tpi_app';
    EXECUTE 'DROP INDEX IF EXISTS tpi.usuarios_usuario_lower_uq';
    EXECUTE 'DROP TABLE tpi.usuarios';
END
$$;

COMMIT;
