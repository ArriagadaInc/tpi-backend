# Sesion archivada: CRM-EMBUDO-3-TABLERO-deployer-preparing

- Archivada: 2026-12-18T16:18:16Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-EMBUDO-3-TABLERO
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: resolve_to_preparing (BLOCKED_HUMAN -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-18T15:12:18Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-TABLERO-deployer-preparing-aws-session-expired.md

## Estado reciente
- 2026-12-18 (reviewer, claude-202612180324-reviewer-sup1f7645): DECISION: review REJECTED CRM-EMBUDO-3-TABLERO en 802f23d (PR #220, arbol d722a030, CI verde run 50215731603 6/6, al dia con main bc1cbf0). R1 major: el selector de la ficha no ofrece el estado actual (AC-7) y preselecciona un destino real, asi que «Guardar estado» sin cambios mueve el lead. Minors: R2, el motivo de la tarjeta no se refresca al mover sin recargar; R3, el foco se pierde tras confirmar Perdido. Info: R4 y R5. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/review-01.json.
- 2026-12-18 (reviewer, claude-202612180351-reviewer-sup5ca5fc): DECISION: review APPROVED CRM-EMBUDO-3-TABLERO en fda67c4 (PR #220, arbol 1c74a104, CI verde run 50219034330 6/6, al dia con main bc1cbf0). R1-R5 resueltos; 127 pruebas PASS local. Info R6: falta prueba web de la ficha sin estado_lead (400 sin mover) y `required` en el select. Recordatorio: migracion 014 en DEV antes del deploy; AC-1/AC-5 visuales para el humano. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/review-02.json.
- 2026-12-18 (developer, other-202612180330-developer-sup4e6b8e): DECISION: retrabajo R1-R5 en fda67c4 (PR #220, CI verde 6/6). R1: placeholder sin valor (selected disabled) con el estado actual en la ficha; R2/R3/R4: updateCardPerdida (motivo al mover), focusCard (foco a la tarjeta movida) y cancel/close en captura en board.js; R5: prueba exhaustiva allowed_transition_targets vs validate_transition y potential_target_states. 111 tests PASS local + node --check OK. Sin migraciones.
- 2026-12-18 (deployer, claude-202612180354-deployer-sup0c3449): DECISION: PR #220 mergeado con merge_reviewed_pr.py; release f4b8909346193b5aace5dba6591cad837c095606 (squash, parent bc1cbf0), arbol 1c74a104 == reviewed_tree. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/merge-01.json. merged -> PREPARING_DEPLOYMENT.
- 2026-12-18 (humano/operacion): DECISION: resolution-01.json destrabo BLOCKED_HUMAN -> PREPARING_DEPLOYMENT tras reautenticar AWS tpi-dev. Por limite semanal de Claude Code (reset 2026-12-20 12:00), el humano autorizo switchear reviewer y deployer a `other` (DeepAgents con Opus/Sonnet via HARNESS_ANTHROPIC_API_KEY) usando `harness-deepagents/scripts/switch-runtime.ps1 deepagents` (reversible en 1 comando con `switch-runtime.ps1 claude`). Ver `harness-deepagents/docs/BITACORA.md`.
- 2026-12-18 (deployer, other-202612181614-deployer-sup2a8ad4): DECISION: candidate listo para release f4b8909346193b5aace5dba6591cad837c095606. Preflight PASS (cuenta 821656895812, us-east-2, environment Ready/Green/Ok con LKG h3-crm-ui-8-celular-y-adjuntos-9143ca9-domainlocked-r1, digests del LKG presentes, Promote deshabilitado). Se reutiliza el run de publish 50332436550 (workflow_dispatch, headSha = release, 7/7 success, ya completado al iniciar la sesion; no hubo segundo dispatch); scan HIGH/CRITICAL 0 en ambas imagenes; bundle domain-locked reproducible sha256 6ac7ada9; S3 y AV h3-crm-embudo-3-tablero-f4b8909-domainlocked-r1 (UNPROCESSED). Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/candidate-01.json. Se registra `candidate_ready`; sigue el Reviewer.
- DECISION: la migracion 014 no es verificable por el Deployer; queda como precondicion del Human Gate (la confirma el humano al aprobar).
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
