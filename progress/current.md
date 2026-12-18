# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: IDLE (rol: human)
- Tarea: ninguna
- Proximo paso: Humano elige tarea: python scripts/harness/approve.py activate --task <ID>
- Ultima transicion: close (DONE -> IDLE)
- Actualizado: 2026-12-17T19:27:56Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-2-REGLAS-closure.md

## Estado reciente
- 2026-12-17 (ORQUESTADOR INTERACTIVO): INSTRUCCION para el rework de CRM-EMBUDO-2-REGLAS. El turno anterior quedo detenido por el guard: escribio el payload de evidencia con una ruta mal formada (C:\...\tpi-backend\c\desarrollos\...\payloads\developer.json, por usar la forma /c/desarrollos/...). El codigo del rework ya esta commiteado y publicado (60ff565). Falta solo: esperar el CI de ese SHA, escribir el payload en la ruta absoluta de Windows C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-runtime\payloads\developer.json (con C:\ o C:/, nunca con /c/), registrar la evidencia y pasar a READY_FOR_REVIEW. No rehacer el codigo.
- 2026-12-17 (HUMANO, confirmado en el chat): DECISION sobre R3 de CRM-EMBUDO-2-REGLAS. El Socio puede marcar un lead como perdido desde cualquier estado (incluidos nuevo y cerrado), con motivo. Es el comportamiento actual: no se cambia y R3 queda resuelto.
- 2026-12-17 (reviewer, claude-202612171922-reviewer-sup1cf5bc): DECISION: review APPROVED CRM-EMBUDO-2-REGLAS en 60ff565 (PR #217, arbol 0e6cb8f3, CI verde run 50132390967 6/6, al dia con main 886acfb). R1/R2 corregidos con pruebas que capturan el UPDATE y la auditoria y el cableado de agenda; R4 pasos origen==destino descartados. Queda R4b minor (suma de bases legacy en el funnel puede contar dos veces un lead). Evidencia: evidence/CRM-EMBUDO-2-REGLAS/reviewer/review-02.json.
- 2026-12-17 (deployer, claude-202612171925-deployer-sup638ce8): DECISION: PR #217 mergeado (squash, match-head-commit 60ff565) -> release_sha c8451bd en main; arbol 0e6cb8f3 == reviewed_tree. deploy_required=false: sin deploy (no desplegar hasta aplicar 014 en DEV y tener la pantalla de la tarea siguiente). Evidencia: evidence/CRM-EMBUDO-2-REGLAS/deployment/merge-01.json.
- 2026-12-17: Tarea CRM-EMBUDO-2-REGLAS cerrada; resumen en tasks/completed/CRM-EMBUDO-2-REGLAS.yaml

## Bloqueos
- Ninguno.
