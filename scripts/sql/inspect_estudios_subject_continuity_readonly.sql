-- Purpose: Read-only verification of identity continuity before deploying
-- CRM-USUARIOS-2-MODULO (F-6). The CRM now authenticates against tpi.usuarios and
-- uses str(id_usuario) as the AuthenticatedUser.subject; before the change the
-- subject came from the user configuration and was an arbitrary stable string.
--
-- This script counts the saved pension studies (tpi.estudios_pension) whose
-- creado_por_subject is NOT a UUID present in tpi.usuarios, i.e. studies whose
-- author identity cannot be matched after the cutover.
--
-- Target environment: AWS DEV (read-only). No writes, no DDL, no side effects.
-- PII: returns only counts, never study contents, names or payloads.
--
-- Execution (human, before the deploy gate, with tpi_admin by the tunnel):
--   psql -h localhost -p 5433 -U tpi_admin -d tpi -f scripts/sql/inspect_estudios_subject_continuity_readonly.sql
--
-- Interpretation:
--   0 filas  -> no hay estudios que pierdan su autor; el impacto de identidad es nulo.
--   N filas  -> esos estudios dejan de ser "propios" del Runner/Coordinador al
--               reautenticar contra la base (los Socios los siguen viendo). Antes de
--               desplegar hace falta una tarea previa que conserve el subject historico
--               (columna en tpi.usuarios y carga/mapping).

BEGIN TRANSACTION READ ONLY;

SELECT
    current_database() AS database_name,
    current_user AS effective_user;

SELECT COUNT(*) AS estudios_con_creador_ajeno_a_usuarios
FROM tpi.estudios_pension e
WHERE NOT EXISTS (
    SELECT 1
    FROM tpi.usuarios u
    WHERE u.id_usuario::text = e.creado_por_subject
);

-- Detalle acotado (sin datos personales ni contenido): solo el subject y la fecha
-- de actualizacion, para que el humano pueda decidir. Nunca devuelve el JSON de
-- datos_fijos/simulaciones ni el nombre del cliente.
SELECT
    e.creado_por_subject,
    e.updated_at
FROM tpi.estudios_pension e
WHERE NOT EXISTS (
    SELECT 1
    FROM tpi.usuarios u
    WHERE u.id_usuario::text = e.creado_por_subject
)
ORDER BY e.updated_at;

COMMIT;
