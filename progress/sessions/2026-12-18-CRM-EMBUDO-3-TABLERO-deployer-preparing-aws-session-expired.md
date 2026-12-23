# Sesion archivada: CRM-EMBUDO-3-TABLERO-deployer-preparing-aws-session-expired

- Archivada: 2026-12-18T03:57:12Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-EMBUDO-3-TABLERO
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: merged_deploy (MERGING -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-18T03:55:56Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-TABLERO-review-2.md

## Estado reciente
- 2026-12-17 (ORQUESTADOR INTERACTIVO): INSTRUCCION para CRM-EMBUDO-3-TABLERO. El turno anterior fue detenido por el guard: quiso editar C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\app\models\crm_transitions.py, la raiz de control. Todo Edit o Write de codigo usa la ruta del worktree: C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-worktrees\CRM-EMBUDO-3-TABLERO-developer-bc1cbf0\... (tambien app\, tests\ y docs\). Antes de cada escritura, comprobar que la ruta contiene .harness-worktrees. Para leer, preferir tambien la ruta del worktree.
- 2026-12-18 (reviewer, claude-202612180324-reviewer-sup1f7645): DECISION: review REJECTED CRM-EMBUDO-3-TABLERO en 802f23d (PR #220, arbol d722a030, CI verde run 50215731603 6/6, al dia con main bc1cbf0). R1 major: el selector de la ficha no ofrece el estado actual (AC-7) y preselecciona un destino real, asi que «Guardar estado» sin cambios mueve el lead. Minors: R2, el motivo de la tarjeta no se refresca al mover sin recargar; R3, el foco se pierde tras confirmar Perdido. Info: R4 y R5. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/review-01.json.
- 2026-12-18 (reviewer, claude-202612180351-reviewer-sup5ca5fc): DECISION: review APPROVED CRM-EMBUDO-3-TABLERO en fda67c4 (PR #220, arbol 1c74a104, CI verde run 50219034330 6/6, al dia con main bc1cbf0). R1-R5 resueltos; 127 pruebas PASS local. Info R6: falta prueba web de la ficha sin estado_lead (400 sin mover) y `required` en el select. Recordatorio: migracion 014 en DEV antes del deploy; AC-1/AC-5 visuales para el humano. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/review-02.json.
- 2026-12-18 (developer, other-202612180330-developer-sup4e6b8e): DECISION: retrabajo R1-R5 en fda67c4 (PR #220, CI verde 6/6). R1: placeholder sin valor (selected disabled) con el estado actual en la ficha; R2/R3/R4: updateCardPerdida (motivo al mover), focusCard (foco a la tarjeta movida) y cancel/close en captura en board.js; R5: prueba exhaustiva allowed_transition_targets vs validate_transition y potential_target_states. 111 tests PASS local + node --check OK. Sin migraciones.
- 2026-12-18 (deployer, claude-202612180354-deployer-sup0c3449): DECISION: PR #220 mergeado con merge_reviewed_pr.py; release f4b8909346193b5aace5dba6591cad837c095606 (squash, parent bc1cbf0), arbol 1c74a104 == reviewed_tree. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/merge-01.json. merged -> PREPARING_DEPLOYMENT.
- BLOCKER: (deployer, misma sesion) en PREPARING_DEPLOYMENT `aws_guard.py sts get-caller-identity` fallo: "Your session has expired. Please reauthenticate using 'aws login'." No es AccessDenied. Sin escrituras AWS ni dispatch de publish. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/failure-01.json. preparation_failed -> BLOCKED_HUMAN.

## Proximo paso
- Humano: reautenticar el perfil AWS `tpi-dev` en su propia terminal y luego `python scripts/harness/approve.py resolve --to PREPARING_DEPLOYMENT --reason <texto>` para reanudar sobre release_sha f4b8909. Recordatorio: migracion 014 aplicada en DEV antes del Human Gate.

## Bloqueos
- Sesion AWS local del perfil tpi-dev vencida; requiere reautenticacion humana.
