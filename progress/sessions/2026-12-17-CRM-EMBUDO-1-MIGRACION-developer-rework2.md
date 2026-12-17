# Sesion archivada: CRM-EMBUDO-1-MIGRACION-developer-rework2

- Archivada: 2026-12-17T14:28:13Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-1-MIGRACION
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: resume_development (REVIEW_REJECTED -> DEVELOPING)
- Actualizado: 2026-12-17T13:58:21Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-1-MIGRACION-review2.md

## Estado reciente
- 2026-12-17 (deployer, claude-202612170203-deployer-supd92261): aceptacion humana AC-1 a AC-3 registrada (acceptance-01). Environment re-observado Ready/Green/Ok con la VersionLabel aprobada, DateUpdated sin cambio; smoke 6/6 PASS. Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/verification-02.json. Se registra `verified`.
- 2026-12-17: Tarea CRM-UI-8-CELULAR-Y-ADJUNTOS cerrada; resumen en tasks/completed/CRM-UI-8-CELULAR-Y-ADJUNTOS.yaml
- 2026-12-17 (reviewer, claude-202612171318-reviewer-supb16167): DECISION: review REJECTED CRM-EMBUDO-1-MIGRACION en b1e5064 (PR #215, arbol 6c3ec040, CI verde run 50060625752). R1 major: scripts/sql/014_preview_embudo_estados.sql:64 usa motivo_perdida, que no existe antes de aplicar 014, asi que la vista previa falla en su uso previsto (AC-4); falta prueba que la ejecute sobre el esquema previo. R2 major: AC-2 exige "los seis motivos del embudo" y no estan definidos en ningun lado; pedir la lista al humano o confirmar que el CHECK se difiere. Forward, auditoria, idempotencia, reversa y privilegios correctos. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-01.json.
- 2026-12-17 (developer, other-202612171323-developer-sup65da5b): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED. R1 corregido: la vista previa `014_preview_embudo_estados.sql` ahora detecta la columna `motivo_perdida` y funciona sobre el esquema previo a 014 (sin la columna) y tambien despues (para la recorrida), ajustando solo la regla `perdido -> perdido`; agregadas pruebas de integracion que la ejecutan en ambos esquemas y la prueba unitaria del contrato. R2 queda como BLOCKER abierto para el humano (ver Bloqueos).
- 2026-12-17 (reviewer, claude-202612171345-reviewer-sup53f00d): DECISION: review REJECTED CRM-EMBUDO-1-MIGRACION en 996d7c3 (PR #215, arbol 1e3d3aca, CI verde run 50065536012, pruebas de integracion de 014 PASSED). R1 corregido y verificado. R2 major sigue abierto: AC-2 «los seis motivos validos» no tiene respaldo y lo debe resolver el humano, no el Developer. R3 minor: la seccion Bloqueos decia «Ninguno» aunque la evidencia del Developer afirmaba que ahi estaba el bloqueo; el Reviewer lo agrego abajo. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-02.json.
- 2026-12-17 (ORQUESTADOR INTERACTIVO, a partir de la maqueta del embudo aprobada por el humano): DECISION sobre R2 de CRM-EMBUDO-1-MIGRACION. Los seis motivos de perdida son, con estos valores exactos en tpi.leads.motivo_perdida: 'no le interesa', 'no contestó en 14 días', 'datos erróneos', 'se arrepintió en el trámite', 'pidió no ser contactado', 'otro'. Agregar en 014 un CHECK que acepte NULL (leads que no estan perdidos) o uno de esos seis, idempotente (solo si no existe), con prueba que acepte cada uno y rechace un valor fuera de la lista; la reversa lo elimina; documentar en docs/database. Con eso R2 queda resuelto sin enmendar AC-2. La conversion y la vista previa no cambian.
- 2026-12-17 (developer, other-202612171357-developer-sup7bf2c8): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED (ronda 2). R2 resuelto con la decision humana: agregado `CHECK` idempotente `leads_motivo_perdida_chk` en `014_create_embudo_estados.sql` (NULL o uno de los seis motivos); la reversa lo elimina con `DROP CONSTRAINT IF EXISTS`; `init_test_database.py` refleja el CHECK en la forma final. Prueba unitaria +1 (contrato del CHECK) y de integracion +1 (acepta los seis y rechaza un valor fuera de la lista). Documentacion al dia: `docs/database/02`, `03`, `04` y `docs/BITACORA.md`. La conversion y la vista previa no cambian. CI verde en 1eaf1c2 (PR #215, 6/6 jobs, cobertura 90.79%); evidencia `developer-03.json` registrada.

## Bloqueos
- Ninguno. El bloqueo previo de AC-2 (los seis motivos validos del embudo) quedo resuelto por decision humana; se agrego el `CHECK` idempotente `leads_motivo_perdida_chk` en 014 con su prueba, y la reversa lo elimina.
