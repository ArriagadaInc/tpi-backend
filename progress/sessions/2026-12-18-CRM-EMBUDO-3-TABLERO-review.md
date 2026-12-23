# Sesion archivada: CRM-EMBUDO-3-TABLERO-review

- Archivada: 2026-12-18T03:29:47Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-EMBUDO-3-TABLERO
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-18T03:25:22Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-TABLERO-developer.md

## Estado reciente
- 2026-12-17 (reviewer, claude-202612171922-reviewer-sup1cf5bc): DECISION: review APPROVED CRM-EMBUDO-2-REGLAS en 60ff565 (PR #217, arbol 0e6cb8f3, CI verde run 50132390967 6/6, al dia con main 886acfb). R1/R2 corregidos con pruebas que capturan el UPDATE y la auditoria y el cableado de agenda; R4 pasos origen==destino descartados. Queda R4b minor (suma de bases legacy en el funnel puede contar dos veces un lead). Evidencia: evidence/CRM-EMBUDO-2-REGLAS/reviewer/review-02.json.
- 2026-12-17 (deployer, claude-202612171925-deployer-sup638ce8): DECISION: PR #217 mergeado (squash, match-head-commit 60ff565) -> release_sha c8451bd en main; arbol 0e6cb8f3 == reviewed_tree. deploy_required=false: sin deploy (no desplegar hasta aplicar 014 en DEV y tener la pantalla de la tarea siguiente). Evidencia: evidence/CRM-EMBUDO-2-REGLAS/deployment/merge-01.json.
- 2026-12-17: Tarea CRM-EMBUDO-2-REGLAS cerrada; resumen en tasks/completed/CRM-EMBUDO-2-REGLAS.yaml
- 2026-12-17 (ORQUESTADOR INTERACTIVO): INSTRUCCION para CRM-EMBUDO-3-TABLERO. El payload de evidencia se escribe en la ruta absoluta de Windows C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-runtime\payloads\developer.json (con C:\ o C:/, nunca con /c/: el guard lo niega y detiene el orquestador). El codigo, solo dentro del worktree.
- 2026-12-17 (ORQUESTADOR INTERACTIVO): INSTRUCCION para CRM-EMBUDO-3-TABLERO. El turno anterior fue detenido por el guard: quiso editar C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\app\models\crm_transitions.py, la raiz de control. Todo Edit o Write de codigo usa la ruta del worktree: C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-worktrees\CRM-EMBUDO-3-TABLERO-developer-bc1cbf0\... (tambien app\, tests\ y docs\). Antes de cada escritura, comprobar que la ruta contiene .harness-worktrees. Para leer, preferir tambien la ruta del worktree.
- 2026-12-18 (reviewer, claude-202612180324-reviewer-sup1f7645): DECISION: review REJECTED CRM-EMBUDO-3-TABLERO en 802f23d (PR #220, arbol d722a030, CI verde run 50215731603 6/6, al dia con main bc1cbf0). R1 major: el selector de la ficha no ofrece el estado actual (AC-7) y preselecciona un destino real, asi que «Guardar estado» sin cambios mueve el lead. Minors: R2, el motivo de la tarjeta no se refresca al mover sin recargar; R3, el foco se pierde tras confirmar Perdido. Info: R4 y R5. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/review-01.json.

## Bloqueos
- Ninguno.
