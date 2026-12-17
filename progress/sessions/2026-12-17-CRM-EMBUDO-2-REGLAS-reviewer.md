# Sesion archivada: CRM-EMBUDO-2-REGLAS-reviewer

- Archivada: 2026-12-17T18:48:36Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-EMBUDO-2-REGLAS
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-17T18:44:42Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-2-REGLAS-developer-2.md

## Estado reciente
- 2026-12-17 (developer, other-202612171357-developer-sup7bf2c8): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED (ronda 2). R2 resuelto con la decision humana: agregado `CHECK` idempotente `leads_motivo_perdida_chk` en `014_create_embudo_estados.sql` (NULL o uno de los seis motivos); la reversa lo elimina con `DROP CONSTRAINT IF EXISTS`; `init_test_database.py` refleja el CHECK en la forma final. Prueba unitaria +1 (contrato del CHECK) y de integracion +1 (acepta los seis y rechaza un valor fuera de la lista). Documentacion al dia: `docs/database/02`, `03`, `04` y `docs/BITACORA.md`. La conversion y la vista previa no cambian. CI verde en 1eaf1c2 (PR #215, 6/6 jobs, cobertura 90.79%); evidencia `developer-03.json` registrada.
- 2026-12-17 (reviewer, claude-202612171428-reviewer-sup50fc1b): DECISION: review APPROVED CRM-EMBUDO-1-MIGRACION en 1eaf1c2 (PR #215, arbol f1e4748f, CI verde run 50074014359, 7 pruebas de integracion de 014 PASSED). R2 resuelto: CHECK idempotente leads_motivo_perdida_chk con los seis motivos, eliminado por la reversa, con prueba que rechaza un valor fuera de la lista. R4 info: la lista de motivos viene de la DECISION del orquestador (maqueta aprobada por el humano); el humano la confirma antes de aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-03.json.
- 2026-12-17 (deployer, claude-202612171433-deployer-sup969962): DECISION: PR #215 mergeado (squash, match-head-commit 1eaf1c2) como release_sha e849e06 en main; release_tree == reviewed_tree f1e4748f. Clase D sin deploy (deploy_required=false): transicion merged -> DONE. Pendiente humano: confirmar la lista de los seis motivos (R4), correr 014_preview y aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/deployment/merge-01.json.
- 2026-12-17: Tarea CRM-EMBUDO-1-MIGRACION cerrada; resumen en tasks/completed/CRM-EMBUDO-1-MIGRACION.yaml
- 2026-12-17 (reviewer, claude-202612171843-reviewer-sup22cf7b): DECISION: review REJECTED CRM-EMBUDO-2-REGLAS en 8e043ec (PR #217, arbol 48f46368, CI verde run 50127049161). R1 major: al salir de perdido no se borran motivo ni detalle si el formulario los envia (el UPDATE guarda lo que mande el cliente para cualquier destino; reproducido con reapertura de coordinator/ceo). R2 major: faltan pruebas que fallen sin la limpieza (AC-6), sin el motivo en la auditoria (AC-7) y sin el cableado de agenda en_tramite en el repositorio (AC-8). R3 info (Socio a perdido desde nuevo/cerrado), R4 minor (funnel con pasos origen==destino). Evidencia: evidence/CRM-EMBUDO-2-REGLAS/reviewer/review-01.json.
- 2026-12-17 (ORQUESTADOR INTERACTIVO): DECISION sobre el bloqueo de CRM-EMBUDO-2-REGLAS. El pin de busybox ya esta arreglado en main (PR 218, fix(docker) a r35, main 886acfb). Para desbloquear: traer origin/main a la rama del PR 217 (git fetch y git merge origin/main desde su worktree, sin rebase), publicar con la herramienta de publicacion, esperar el CI y, si queda verde, registrar la evidencia y pasar a READY_FOR_REVIEW. El bloqueo de Docker Build queda cerrado; no tocar el Dockerfile ni el CI.

## Bloqueos
- Ninguno.
