# Sesion archivada: CRM-UI-5-AJUSTES-candidate-review

- Archivada: 2026-12-13T15:59:27Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-UI-5-AJUSTES
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-13T15:56:17Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-13-CRM-UI-5-AJUSTES-deployer-candidate.md

## Estado reciente
- 2026-12-13: Tarea CRM-UI-4-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-4-AJUSTES.yaml
- 2026-12-13: Tarea CRM-UI-5-TABLERO-MOVER cerrada; resumen en tasks/completed/CRM-UI-5-TABLERO-MOVER.yaml
- DECISION: review CRM-UI-5-AJUSTES (sesion claude-202612131535-reviewer-sup1b4b03): APPROVED sobre 77955a5 (arbol e25b28e), CI 49127442211 verde, 33 pruebas del tablero PASS en worktree. Verifique la observacion del orquestador: AC-3 si abre el formulario desplegado (?agendar=1 abre el details); el menu re-agrega un origen no permitido, la ficha con reunion vigente y el offset de «Ver mas» son hallazgos minor (F-2..F-4), el servidor sigue siendo la autoridad. Evidencia: evidence/CRM-UI-5-AJUSTES/reviewer/review-02.json
- DECISION: merge + candidate CRM-UI-5-AJUSTES (sesion claude-202612131538-deployer-supf2d129): PR 193 squash-mergeado con match-head-commit (release 41b405d, arbol e25b28e == revisado). Publish run 49129378436 success, scan HIGH/CRITICAL 0 en ambas imagenes, bundle domain-locked reproducible (sha256 74004204...). AV h3-crm-ui-5-ajustes-41b405d-domainlocked-r1 UNPROCESSED; LKG observado h3-crm-ui-5-tablero-mover-575b51b-domainlocked-r1 con digests presentes en ECR. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/merge-01.json y candidate-01.json
- DECISION: candidate_review CRM-UI-5-AJUSTES (sesion claude-202612131556-reviewer-sup488ed8): APPROVED. Arbol del release e25b28e == revisado; publish run 49129378436 success; scan HIGH/CRITICAL 0; bundle reproducido (sha256 74004204...) == S3 == AV; LKG sano con digests en ECR; plan version-only. Evidencia: evidence/CRM-UI-5-AJUSTES/reviewer/candidate_review-01.json
- INSTRUCCION (ORQUESTADOR INTERACTIVO, 2026-12-13, CRM-UI-5-AJUSTES, SOLO si el humano RECHAZA el despliegue y vuelves como Developer): parte de `origin/main`, que ya trae tu primer cambio; lee el motivo en `evidence/CRM-UI-5-AJUSTES/approvals/` y los hallazgos F-2 a F-4 de `reviewer/review-02.json`. Corrige: (1) `syncCardMoveMenu` vuelve a ofrecer el estado de origen solo si su columna tiene `data-can-drop`; (2) con reunion vigente, o en cualquier caso sin formulario, elegir «Reunion agendada» debe explicar por que y que hacer, sin dejar al usuario en una ficha sin formulario ni explicacion, y sin cambiar las reglas de agenda; (3) cuando si se puede agendar, la ficha se abre con el formulario a la vista (ancla o JS en archivo estatico; la CSP no admite scripts inline); (4) «Ver mas» no salta ni repite tarjetas tras mover sin recargar. Pruebas que fallen sin cada arreglo y entrada en `docs/BITACORA.md`. ANTES de crear tu worktree nuevo retira el de la ronda anterior (esta limpio) con `python scripts/harness/worktree.py remove --name CRM-UI-5-AJUSTES-developer-85ce675`; si queda, el guard niega el commit del nuevo. Usa una rama nueva, `harness/CRM-UI-5-AJUSTES-retrabajo` (la anterior ya existe). El guard niega `rm -rf` y `git config`; `git commit` va solo y con la ruta literal del worktree; edita solo en tu worktree.

## Bloqueos
- Ninguno.
