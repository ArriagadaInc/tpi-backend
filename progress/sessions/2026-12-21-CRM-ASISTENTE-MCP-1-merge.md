# Sesion archivada: CRM-ASISTENTE-MCP-1-merge

- Archivada: 2026-12-21T16:54:31Z
- Estado: BLOCKED_HUMAN

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: BLOCKED_HUMAN (rol: human)
- Tarea: CRM-ASISTENTE-MCP-1
- Proximo paso: Humano en su terminal: python scripts/harness/approve.py resolve --to <ESTADO> --reason <texto>
- Ultima transicion: merged_non_fast_path (MERGING -> BLOCKED_HUMAN)
- Actualizado: 2026-12-21T16:54:07Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-ASISTENTE-MCP-1-reviewer-r2.md

## Estado reciente
- 2026-12-21 (deployer, other-202612211356-deployer-supd32084): DECISION: aceptacion humana registrada (acceptance-01: AC-1, AC-2, AC-3, AC-5 accepted, 13:55:06Z). Reconfirmado read-only: environment Ready/Green/Ok con VersionLabel h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 (DateUpdated sin cambios) y smoke publico 200. Sin escrituras AWS. Evidencia final: evidence/CRM-LEADS-BUSCADOR-1/deployment/verification-02.json (todos los AC met). Siguiente: `verified` (-> DONE).
- 2026-12-21: Tarea CRM-LEADS-BUSCADOR-1 cerrada; resumen en tasks/completed/CRM-LEADS-BUSCADOR-1.yaml
- 2026-12-21 (reviewer, other-202612211619-reviewer-sup549a0d): DECISION: CRM-ASISTENTE-MCP-1 REJECTED en SHA 96578ca (tree ac78b0d, PR #229, CI run 50842227261 verde 6/6). Majors: R1-F1 X-TPI-User-Role nunca se propaga del usuario al cliente MCP; R1-F2 respuestas MCP/LLM malformadas (JSON invalido, choices no dict) terminan en HTTP 500; R1-F3 falta prueba del 404 por peer no-loopback; R1-F4 sin prueba no-XSS y prueba de no-fuga de secretos vacua. Minors: pruebas de longitud/Runner POST/timeout, historial duplicado en asistente.js, salida --json de auditoria CSS no adjunta. Evidencia: evidence/CRM-ASISTENTE-MCP-1/reviewer/review-01.json. Siguiente: Developer (rework ronda 1).
- 2026-12-21 (developer, other-202612211626-developer-sup456749): DECISION: rework ronda 1 de CRM-ASISTENTE-MCP-1 en SHA fe04ee3 (PR #229). Corregidos R1-F1..F8: propagacion del rol al transporte MCP (X-TPI-User-Role), parseo JSON/SSE envuelto en McpProtocolError + validacion de choices[0], pruebas de 404 no-loopback y 127.0.0.1, no-fuga de secretos y no-XSS, 400 por longitud/403 Runner POST/timeout, historial del widget sin turno duplicado, salida --json de auditoria CSS adjunta y rechazo de valores no finitos. CI verde 6/6 en el SHA exacto. Evidencia: evidence/CRM-ASISTENTE-MCP-1/developer/developer-02.json. Siguiente: Reviewer (revision ronda 2).
- 2026-12-21 (reviewer, other-202612211649-reviewer-sup12f9e3): DECISION: CRM-ASISTENTE-MCP-1 APPROVED en SHA fe04ee3 (tree a4a6700, PR #229, CI run 50848624828 verde 6/6 en el SHA exacto). R1-F1..F8 verificados como resueltos en codigo y pruebas; 73 pruebas afectadas pasan en local (--no-cov); alcance clase C intacto. Solo hallazgos info (token MCP efimero asume un worker; no-XSS visual queda a verificacion humana). AC-7 pendiente de verificacion humana en AWS DEV. Evidencia: evidence/CRM-ASISTENTE-MCP-1/reviewer/review-02.json. Siguiente: merge (Deployer).
- 2026-12-21 (deployer, other-202612211652-deployer-sup115358): DECISION: PR #229 mergeado con merge_reviewed_pr.py (squash, match-head-commit fe04ee3). release_sha 5508e1cbd5bd8626b42c463d73546f7e48063c23, release_tree a4a6700 == reviewed_tree (parent unico 644cf6c). Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/merge-01.json. La transicion `merged` aplico `merged_non_fast_path` (clase de cambio C fuera de harness_deployable_classes [A, B]) y el estado paso a BLOCKED_HUMAN. Sin acceso AWS ni build de candidate.

## Bloqueos
- BLOCKER: CRM-ASISTENTE-MCP-1 (clase C) ya esta en main (5508e1c) pero no es fast path del Harness: BLOCKED_HUMAN. El humano decide el siguiente paso con `approve.py resolve --to <ESTADO> --reason <texto>`.
