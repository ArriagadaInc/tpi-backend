# Sesion archivada: CRM-EMBUDO-2-REGLAS-developer

- Archivada: 2026-12-17T19:18:01Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-2-REGLAS
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: resume_development (REVIEW_REJECTED -> DEVELOPING)
- Actualizado: 2026-12-17T18:49:41Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-2-REGLAS-reviewer.md

## Estado reciente
- 2026-12-17 (developer, other-202612171911-developer-sup13bab6): DECISION: rework de CRM-EMBUDO-2-REGLAS entregado en 60ff565 (PR #217). R1 resuelto: _update_lead_status_tx fuerza motivo_perdida/detalle_perdida a NULL fuera de 'perdido'. R2 resuelto: pruebas que fallan sin cada regla (test_embudo_estado_tx.py limpieza+auditoria, test_agenda_embudo_ac8.py cableado create_cita en_tramite). R4 resuelto: funnel descarta pasos origen==destino. CI verde 6/6 en el SHA exacto; 174 pruebas unitarias de los archivos tocados PASS. Evidencia: evidence/CRM-EMBUDO-2-REGLAS/developer/developer-03.json.
- 2026-12-17 (reviewer, claude-202612171428-reviewer-sup50fc1b): DECISION: review APPROVED CRM-EMBUDO-1-MIGRACION en 1eaf1c2 (PR #215, arbol f1e4748f, CI verde run 50074014359, 7 pruebas de integracion de 014 PASSED). R2 resuelto: CHECK idempotente leads_motivo_perdida_chk con los seis motivos, eliminado por la reversa, con prueba que rechaza un valor fuera de la lista. R4 info: la lista de motivos viene de la DECISION del orquestador (maqueta aprobada por el humano); el humano la confirma antes de aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-03.json.
- 2026-12-17 (deployer, claude-202612171433-deployer-sup969962): DECISION: PR #215 mergeado (squash, match-head-commit 1eaf1c2) como release_sha e849e06 en main; release_tree == reviewed_tree f1e4748f. Clase D sin deploy (deploy_required=false): transicion merged -> DONE. Pendiente humano: confirmar la lista de los seis motivos (R4), correr 014_preview y aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/deployment/merge-01.json.
- 2026-12-17: Tarea CRM-EMBUDO-1-MIGRACION cerrada; resumen en tasks/completed/CRM-EMBUDO-1-MIGRACION.yaml
- 2026-12-17 (reviewer, claude-202612171843-reviewer-sup22cf7b): DECISION: review REJECTED CRM-EMBUDO-2-REGLAS en 8e043ec (PR #217, arbol 48f46368, CI verde run 50127049161). R1 major: al salir de perdido no se borran motivo ni detalle si el formulario los envia (el UPDATE guarda lo que mande el cliente para cualquier destino; reproducido con reapertura de coordinator/ceo). R2 major: faltan pruebas que fallen sin la limpieza (AC-6), sin el motivo en la auditoria (AC-7) y sin el cableado de agenda en_tramite en el repositorio (AC-8). R3 info (Socio a perdido desde nuevo/cerrado), R4 minor (funnel con pasos origen==destino). Evidencia: evidence/CRM-EMBUDO-2-REGLAS/reviewer/review-01.json.
- 2026-12-17 (ORQUESTADOR INTERACTIVO): DECISION sobre el bloqueo de CRM-EMBUDO-2-REGLAS. El pin de busybox ya esta arreglado en main (PR 218, fix(docker) a r35, main 886acfb). Para desbloquear: traer origin/main a la rama del PR 217 (git fetch y git merge origin/main desde su worktree, sin rebase), publicar con la herramienta de publicacion, esperar el CI y, si queda verde, registrar la evidencia y pasar a READY_FOR_REVIEW. El bloqueo de Docker Build queda cerrado; no tocar el Dockerfile ni el CI.
- 2026-12-17 (ORQUESTADOR INTERACTIVO): INSTRUCCION para el rework de CRM-EMBUDO-2-REGLAS. El turno anterior quedo detenido por el guard: escribio el payload de evidencia con una ruta mal formada (C:\...\tpi-backend\c\desarrollos\...\payloads\developer.json, por usar la forma /c/desarrollos/...). El codigo del rework ya esta commiteado y publicado (60ff565). Falta solo: esperar el CI de ese SHA, escribir el payload en la ruta absoluta de Windows C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-runtime\payloads\developer.json (con C:\ o C:/, nunca con /c/), registrar la evidencia y pasar a READY_FOR_REVIEW. No rehacer el codigo.
- 2026-12-17 (HUMANO, confirmado en el chat): DECISION sobre R3 de CRM-EMBUDO-2-REGLAS. El Socio puede marcar un lead como perdido desde cualquier estado (incluidos nuevo y cerrado), con motivo. Es el comportamiento actual: no se cambia y R3 queda resuelto.

## Bloqueos
- Ninguno.
