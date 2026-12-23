# Sesion archivada: CRM-EMBUDO-3-TABLERO-candidate-review

- Archivada: 2026-12-18T16:22:20Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-EMBUDO-3-TABLERO
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-18T16:18:21Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-TABLERO-deployer-preparing.md

## Estado reciente
- 2026-12-18 (deployer, claude-202612180354-deployer-sup0c3449): DECISION: PR #220 mergeado con merge_reviewed_pr.py; release f4b8909346193b5aace5dba6591cad837c095606 (squash, parent bc1cbf0), arbol 1c74a104 == reviewed_tree. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/merge-01.json. merged -> PREPARING_DEPLOYMENT.
- 2026-12-18 (humano/operacion): DECISION: resolution-01.json destrabo BLOCKED_HUMAN -> PREPARING_DEPLOYMENT tras reautenticar AWS tpi-dev. Por limite semanal de Claude Code (reset 2026-12-20 12:00), el humano autorizo switchear reviewer y deployer a `other` (DeepAgents con Opus/Sonnet via HARNESS_ANTHROPIC_API_KEY) usando `harness-deepagents/scripts/switch-runtime.ps1 deepagents` (reversible en 1 comando con `switch-runtime.ps1 claude`). Ver `harness-deepagents/docs/BITACORA.md`.
- 2026-12-18 (deployer, other-202612181614-deployer-sup2a8ad4): DECISION: candidate listo para release f4b8909346193b5aace5dba6591cad837c095606. Preflight PASS (cuenta 821656895812, us-east-2, environment Ready/Green/Ok con LKG h3-crm-ui-8-celular-y-adjuntos-9143ca9-domainlocked-r1, digests del LKG presentes, Promote deshabilitado). Se reutiliza el run de publish 50332436550 (workflow_dispatch, headSha = release, 7/7 success, ya completado al iniciar la sesion; no hubo segundo dispatch); scan HIGH/CRITICAL 0 en ambas imagenes; bundle domain-locked reproducible sha256 6ac7ada9; S3 y AV h3-crm-embudo-3-tablero-f4b8909-domainlocked-r1 (UNPROCESSED). Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/candidate-01.json. Se registra `candidate_ready`; sigue el Reviewer.
- DECISION: la migracion 014 no es verificable por el Deployer; queda como precondicion del Human Gate (la confirma el humano al aprobar).
- 2026-12-18 (reviewer, other-202612181618-reviewer-sup9ca3a3): DECISION: candidate APPROVED (cause null). Verificado de forma independiente: arbol release 1c74a104 == reviewed_tree, release_sha == origin/main, publish run 50332436550 success en el SHA, digests app f2a597e7 / caddy 369d37eb ACTIVE con scan sin hallazgos, bundle reconstruido sha256 6ac7ada9 identico, S3 checksum y AV SourceBundle coinciden, LKG h3-crm-ui-8-...-r1 Ready/Green/Ok con AV, bundle y digests presentes. Plan version-only y rollback de un intento conformes. Migracion 014 aditiva y compatible con el LKG. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/candidate_review-01.json.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.

## Bloqueos
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
