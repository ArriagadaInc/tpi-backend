-- CRM-PROD-CONFIG-1 / migracion 016: vista de solo lectura tpi.vw_solicitudes_google_sheet.
--
-- Objetivo: versionar una vista de solo lectura, pensada para el dueno o un
-- administrador, que expone las solicitudes de simulacion de pension ingeridas desde
-- Google Sheets. La forma de columnas y la consulta se reconstruyen a partir del
-- contrato del criterio de aceptacion AC-4 (no se inspecciono la definicion de AWS
-- DEV); su equivalencia exacta con la vista vigente en DEV esta PENDIENTE y debe
-- compararse contra DEV (pg_get_viewdef, sin datos) antes de aplicarla en una base
-- nueva (por ejemplo produccion). Sirve para que una base nueva se arme con los
-- scripts, para el reporte/export operativo del dueno, sin exponer PII completa a la
-- aplicacion.
--
-- Columnas (en orden):
--   fecha_registro              -> l.fecha_ingreso (momento de registro/ingesta)
--   nombre_completo             -> p.nombre_completo
--   rut                         -> p.rut
--   correo_electronico          -> p.email
--   telefono                    -> p.telefono
--   fecha_nacimiento            -> p.fecha_nacimiento
--   genero                      -> p.genero
--   estado_civil                -> p.estado_civil
--   afp_actual                  -> l.afp_actual
--   saldo_acumulado_afp         -> l.saldo_afp
--   comentarios_adicionales     -> l.comentarios
--   acepta_terminos_y_privacidad-> consentimiento mas reciente del lead
--   autoriza_contacto           -> c.finalidad_contacto
--   id_solicitud                -> l.id_lead
--   estado_lead                 -> l.estado_lead
--   origen_lead                 -> l.origen_lead
--
-- El consentimiento se resuelve con LEFT JOIN LATERAL sobre tpi.consentimientos:
-- se toma el consentimiento mas reciente del lead (por fecha_aceptacion y, en
-- empate, por created_at), de modo que la vista devuelve una fila por lead aunque
-- existan varios consentimientos; si no hay consentimiento, las dos columnas
-- booleanas se proyectan como false.
--
-- Aislamiento de permisos: la vista NO es para la aplicacion. Se revoca
-- explicitamente cualquier privilegio de PUBLIC y no se concede SELECT a tpi_app
-- ni a tpi_mcp_ro (solo accesible por el dueno/administrador). Ademas se revoca
-- cualquier privilegio explicito residual sobre la vista a roles distintos del dueno
-- (drift), de modo que una segunda corrida elimina un grant agregado manualmente.
--
-- Preflight (aborta con mensaje claro):
--   - falta el esquema tpi
--   - falta tpi.leads, tpi.personas o tpi.consentimientos
--
-- Repetible e idempotente: CREATE OR REPLACE VIEW; una segunda corrida no cambia
-- la definicion y el REVOKE no falla.
--
-- Este script NO se aplica en AWS RDS DEV ni en PROD en la etapa de desarrollo: la
-- tarea solo versiona los artefactos (change_class C) y no toca recursos de AWS.
--
-- Rollback: scripts/sql/016_drop_vw_solicitudes_google_sheet.sql

BEGIN;

DO $$
DECLARE
    v_schema boolean;
    v_leads boolean;
    v_personas boolean;
    v_consentimientos boolean;
BEGIN
    SELECT to_regnamespace('tpi') IS NOT NULL INTO v_schema;
    IF NOT v_schema THEN
        RAISE EXCEPTION '016 preflight failed: falta el esquema tpi';
    END IF;

    SELECT to_regclass('tpi.leads') IS NOT NULL INTO v_leads;
    IF NOT v_leads THEN
        RAISE EXCEPTION '016 preflight failed: falta tpi.leads';
    END IF;

    SELECT to_regclass('tpi.personas') IS NOT NULL INTO v_personas;
    IF NOT v_personas THEN
        RAISE EXCEPTION '016 preflight failed: falta tpi.personas';
    END IF;

    SELECT to_regclass('tpi.consentimientos') IS NOT NULL INTO v_consentimientos;
    IF NOT v_consentimientos THEN
        RAISE EXCEPTION '016 preflight failed: falta tpi.consentimientos';
    END IF;
END
$$;

CREATE OR REPLACE VIEW tpi.vw_solicitudes_google_sheet AS
SELECT
    l.fecha_ingreso AS fecha_registro,
    p.nombre_completo,
    p.rut,
    p.email AS correo_electronico,
    p.telefono,
    p.fecha_nacimiento,
    p.genero,
    p.estado_civil,
    l.afp_actual,
    l.saldo_afp AS saldo_acumulado_afp,
    l.comentarios AS comentarios_adicionales,
    COALESCE((c.acepta_terminos AND c.acepta_politica_privacidad), false)
        AS acepta_terminos_y_privacidad,
    COALESCE(c.finalidad_contacto, false) AS autoriza_contacto,
    l.id_lead AS id_solicitud,
    l.estado_lead,
    l.origen_lead
FROM tpi.leads l
INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
LEFT JOIN LATERAL (
    SELECT c.acepta_terminos, c.acepta_politica_privacidad, c.finalidad_contacto
    FROM tpi.consentimientos c
    WHERE c.id_lead = l.id_lead
    ORDER BY c.fecha_aceptacion DESC NULLS LAST, c.created_at DESC NULLS LAST
    LIMIT 1
) c ON TRUE;

-- Aislamiento: sin privilegios para PUBLIC ni para los roles de aplicacion/lectura.
-- Se revoca PUBLIC y, cuando existen, tpi_app y tpi_mcp_ro. Para cerrar el drift, se
-- revoca tambien cualquier privilegio explicito residual sobre la vista a roles
-- distintos del dueno.
REVOKE ALL ON tpi.vw_solicitudes_google_sheet FROM PUBLIC;

DO $$
DECLARE
    v_owner oid;
    r RECORD;
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tpi_app') THEN
        EXECUTE 'REVOKE ALL ON tpi.vw_solicitudes_google_sheet FROM tpi_app';
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tpi_mcp_ro') THEN
        EXECUTE 'REVOKE ALL ON tpi.vw_solicitudes_google_sheet FROM tpi_mcp_ro';
    END IF;

    SELECT relowner INTO v_owner
    FROM pg_class
    WHERE oid = 'tpi.vw_solicitudes_google_sheet'::regclass;

    FOR r IN
        SELECT DISTINCT a.grantee AS grantee_oid,
                        pg_get_userbyid(a.grantee) AS grantee_name
        FROM pg_class c
        CROSS JOIN LATERAL aclexplode(c.relacl) AS a
        WHERE c.oid = 'tpi.vw_solicitudes_google_sheet'::regclass
          AND a.grantee <> 0
    LOOP
        IF r.grantee_oid <> v_owner THEN
            EXECUTE format(
                'REVOKE ALL ON tpi.vw_solicitudes_google_sheet FROM %I',
                r.grantee_name
            );
        END IF;
    END LOOP;
END
$$;

COMMIT;
