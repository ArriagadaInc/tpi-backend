# Sesion archivada: CRM-EMBUDO-3-TABLERO-developer-rework

- Archivada: 2026-12-18T03:50:53Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-3-TABLERO
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: resume_development (REVIEW_REJECTED -> DEVELOPING)
- Actualizado: 2026-12-18T03:30:53Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-TABLERO-review.md

## Estado reciente
- 2026-12-17 (deployer, claude-202612171925-deployer-sup638ce8): DECISION: PR #217 mergeado (squash, match-head-commit 60ff565) -> release_sha c8451bd en main; arbol 0e6cb8f3 == reviewed_tree. deploy_required=false: sin deploy (no desplegar hasta aplicar 014 en DEV y tener la pantalla de la tarea siguiente). Evidencia: evidence/CRM-EMBUDO-2-REGLAS/deployment/merge-01.json.
- 2026-12-17: Tarea CRM-EMBUDO-2-REGLAS cerrada; resumen en tasks/completed/CRM-EMBUDO-2-REGLAS.yaml
- 2026-12-17 (ORQUESTADOR INTERACTIVO): INSTRUCCION para CRM-EMBUDO-3-TABLERO. El payload de evidencia se escribe en la ruta absoluta de Windows C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-runtime\payloads\developer.json (con C:\ o C:/, nunca con /c/: el guard lo niega y detiene el orquestador). El codigo, solo dentro del worktree.
- 2026-12-17 (ORQUESTADOR INTERACTIVO): INSTRUCCION para CRM-EMBUDO-3-TABLERO. El turno anterior fue detenido por el guard: quiso editar C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\app\models\crm_transitions.py, la raiz de control. Todo Edit o Write de codigo usa la ruta del worktree: C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-worktrees\CRM-EMBUDO-3-TABLERO-developer-bc1cbf0\... (tambien app\, tests\ y docs\). Antes de cada escritura, comprobar que la ruta contiene .harness-worktrees. Para leer, preferir tambien la ruta del worktree.
- 2026-12-18 (reviewer, claude-202612180324-reviewer-sup1f7645): DECISION: review REJECTED CRM-EMBUDO-3-TABLERO en 802f23d (PR #220, arbol d722a030, CI verde run 50215731603 6/6, al dia con main bc1cbf0). R1 major: el selector de la ficha no ofrece el estado actual (AC-7) y preselecciona un destino real, asi que «Guardar estado» sin cambios mueve el lead. Minors: R2, el motivo de la tarjeta no se refresca al mover sin recargar; R3, el foco se pierde tras confirmar Perdido. Info: R4 y R5. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/review-01.json.
- 2026-12-18 (developer, other-202612180330-developer-sup4e6b8e): DECISION: retrabajo R1-R5 en fda67c4 (PR #220, CI verde 6/6). R1: placeholder sin valor (selected disabled) con el estado actual en la ficha; R2/R3/R4: updateCardPerdida (motivo al mover), focusCard (foco a la tarjeta movida) y cancel/close en captura en board.js; R5: prueba exhaustiva allowed_transition_targets vs validate_transition y potential_target_states. 111 tests PASS local + node --check OK. Sin migraciones.

## Bloqueos
- Ninguno.
