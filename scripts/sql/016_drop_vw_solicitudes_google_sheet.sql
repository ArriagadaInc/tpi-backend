-- CRM-PROD-CONFIG-1 / migracion 016 rollback: DROP VIEW tpi.vw_solicitudes_google_sheet.
--
-- Idempotente y transaccional: solo actua si la vista existe. No toca ninguna
-- tabla ni ningun privilegio de tpi_app/tpi_mcp_ro (la vista no tenia grants;
-- al eliminar la vista desaparecen los suyos). No borra datos de tpi.leads,
-- tpi.personas ni tpi.consentimientos.
--
-- Aplicar solo tras evaluar el rollback conforme al Harness; nunca de forma
-- automatica.

BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_views
        WHERE schemaname = 'tpi' AND viewname = 'vw_solicitudes_google_sheet'
    ) THEN
        DROP VIEW tpi.vw_solicitudes_google_sheet;
    END IF;
END
$$;

COMMIT;
