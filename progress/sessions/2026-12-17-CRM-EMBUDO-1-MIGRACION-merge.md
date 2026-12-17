# Sesion archivada: CRM-EMBUDO-1-MIGRACION-merge

- Archivada: 2026-12-17T14:35:45Z
- Estado: MERGING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: MERGING (rol: deployer)
- Tarea: CRM-EMBUDO-1-MIGRACION
- Proximo paso: Deployer: gh pr merge --squash --match-head-commit <reviewed_sha>, registrar merge y transition.py merged
- Ultima transicion: start_merge (REVIEW_APPROVED -> MERGING)
- Actualizado: 2026-12-17T14:34:44Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-1-MIGRACION-review3.md

## Estado reciente
- 2026-12-17 (developer, other-202612171323-developer-sup65da5b): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED. R1 corregido: la vista previa `014_preview_embudo_estados.sql` ahora detecta la columna `motivo_perdida` y funciona sobre el esquema previo a 014 (sin la columna) y tambien despues (para la recorrida), ajustando solo la regla `perdido -> perdido`; agregadas pruebas de integracion que la ejecutan en ambos esquemas y la prueba unitaria del contrato. R2 queda como BLOCKER abierto para el humano (ver Bloqueos).
- 2026-12-17 (reviewer, claude-202612171345-reviewer-sup53f00d): DECISION: review REJECTED CRM-EMBUDO-1-MIGRACION en 996d7c3 (PR #215, arbol 1e3d3aca, CI verde run 50065536012, pruebas de integracion de 014 PASSED). R1 corregido y verificado. R2 major sigue abierto: AC-2 «los seis motivos validos» no tiene respaldo y lo debe resolver el humano, no el Developer. R3 minor: la seccion Bloqueos decia «Ninguno» aunque la evidencia del Developer afirmaba que ahi estaba el bloqueo; el Reviewer lo agrego abajo. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-02.json.
- 2026-12-17 (ORQUESTADOR INTERACTIVO, a partir de la maqueta del embudo aprobada por el humano): DECISION sobre R2 de CRM-EMBUDO-1-MIGRACION. Los seis motivos de perdida son, con estos valores exactos en tpi.leads.motivo_perdida: 'no le interesa', 'no contestó en 14 días', 'datos erróneos', 'se arrepintió en el trámite', 'pidió no ser contactado', 'otro'. Agregar en 014 un CHECK que acepte NULL (leads que no estan perdidos) o uno de esos seis, idempotente (solo si no existe), con prueba que acepte cada uno y rechace un valor fuera de la lista; la reversa lo elimina; documentar en docs/database. Con eso R2 queda resuelto sin enmendar AC-2. La conversion y la vista previa no cambian.
- 2026-12-17 (developer, other-202612171357-developer-sup7bf2c8): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED (ronda 2). R2 resuelto con la decision humana: agregado `CHECK` idempotente `leads_motivo_perdida_chk` en `014_create_embudo_estados.sql` (NULL o uno de los seis motivos); la reversa lo elimina con `DROP CONSTRAINT IF EXISTS`; `init_test_database.py` refleja el CHECK en la forma final. Prueba unitaria +1 (contrato del CHECK) y de integracion +1 (acepta los seis y rechaza un valor fuera de la lista). Documentacion al dia: `docs/database/02`, `03`, `04` y `docs/BITACORA.md`. La conversion y la vista previa no cambian. CI verde en 1eaf1c2 (PR #215, 6/6 jobs, cobertura 90.79%); evidencia `developer-03.json` registrada.
- 2026-12-17 (reviewer, claude-202612171428-reviewer-sup50fc1b): DECISION: review APPROVED CRM-EMBUDO-1-MIGRACION en 1eaf1c2 (PR #215, arbol f1e4748f, CI verde run 50074014359, 7 pruebas de integracion de 014 PASSED). R2 resuelto: CHECK idempotente leads_motivo_perdida_chk con los seis motivos, eliminado por la reversa, con prueba que rechaza un valor fuera de la lista. R4 info: la lista de motivos viene de la DECISION del orquestador (maqueta aprobada por el humano); el humano la confirma antes de aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-03.json.
- 2026-12-17 (deployer, claude-202612171433-deployer-sup969962): DECISION: PR #215 mergeado (squash, match-head-commit 1eaf1c2) como release_sha e849e06 en main; release_tree == reviewed_tree f1e4748f. Clase D sin deploy (deploy_required=false): transicion merged -> DONE. Pendiente humano: confirmar la lista de los seis motivos (R4), correr 014_preview y aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/deployment/merge-01.json.

## Bloqueos
- Ninguno.
