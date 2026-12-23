# Sesion archivada: CRM-ASISTENTE-MCP-1-deploying

- Archivada: 2026-12-21T18:10:27Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-ASISTENTE-MCP-1
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-21T17:41:24Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-ASISTENTE-MCP-1-candidate-review.md

## Estado reciente
- 2026-12-21 (developer, other-202612211626-developer-sup456749): DECISION: rework ronda 1 de CRM-ASISTENTE-MCP-1 en SHA fe04ee3 (PR #229). Corregidos R1-F1..F8: propagacion del rol al transporte MCP (X-TPI-User-Role), parseo JSON/SSE envuelto en McpProtocolError + validacion de choices[0], pruebas de 404 no-loopback y 127.0.0.1, no-fuga de secretos y no-XSS, 400 por longitud/403 Runner POST/timeout, historial del widget sin turno duplicado, salida --json de auditoria CSS adjunta y rechazo de valores no finitos. CI verde 6/6 en el SHA exacto. Evidencia: evidence/CRM-ASISTENTE-MCP-1/developer/developer-02.json. Siguiente: Reviewer (revision ronda 2).
- 2026-12-21 (reviewer, other-202612211649-reviewer-sup12f9e3): DECISION: CRM-ASISTENTE-MCP-1 APPROVED en SHA fe04ee3 (tree a4a6700, PR #229, CI run 50848624828 verde 6/6 en el SHA exacto). R1-F1..F8 verificados como resueltos en codigo y pruebas; 73 pruebas afectadas pasan en local (--no-cov); alcance clase C intacto. Solo hallazgos info (token MCP efimero asume un worker; no-XSS visual queda a verificacion humana). AC-7 pendiente de verificacion humana en AWS DEV. Evidencia: evidence/CRM-ASISTENTE-MCP-1/reviewer/review-02.json. Siguiente: merge (Deployer).
- 2026-12-21 (deployer, other-202612211652-deployer-sup115358): DECISION: PR #229 mergeado con merge_reviewed_pr.py (squash, match-head-commit fe04ee3). release_sha 5508e1cbd5bd8626b42c463d73546f7e48063c23, release_tree a4a6700 == reviewed_tree (parent unico 644cf6c). Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/merge-01.json. La transicion `merged` aplico `merged_non_fast_path` (clase de cambio C fuera de harness_deployable_classes [A, B]) y el estado paso a BLOCKED_HUMAN. Sin acceso AWS ni build de candidate.
- 2026-12-21 (deployer, other-202612211702-deployer-sup9683d8): DECISION: humano resolvio BLOCKED_HUMAN -> PREPARING_DEPLOYMENT (resolution-01.json, clase C acotada aprobada). Preflight PASS (cuenta 821656895812, us-east-2, env Ready/Green/Ok, LKG observado = h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 con AV, S3 y digests ECR presentes; Promote deshabilitado). Publish run 50853444968 success para release_sha 5508e1c, scan HIGH/CRITICAL = 0 en app y caddy. Bundle domain-locked reproducible (sha256 32e72e32...9570) construido con el template del commit del release (el checkout local de main estaba atrasado). S3 key content-addressed con --if-none-match y AV h3-crm-asistente-mcp-1-5508e1c-domainlocked-r1 (UNPROCESSED, --no-process). Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/candidate-01.json. NOTA para el humano/gate: el asistente nace apagado; habilitar ASSISTANT_ENABLED y la clave del LLM requiere propiedades de entorno de EB fuera del Harness (AC-7). Siguiente: Reviewer (CANDIDATE_REVIEW).
- 2026-12-21 (reviewer, other-202612211720-reviewer-sup038ac5): DECISION: candidate de CRM-ASISTENTE-MCP-1 APPROVED (cause null). release_sha 5508e1c en origin/main, arbol a4a6700 == reviewed_tree; publish run 50853444968 success en el SHA; digests app 1aa030dc / caddy 28158e11 ACTIVE en repos IMMUTABLE con scan HIGH/CRITICAL = 0; bundle reconstruido de forma independiente desde el worktree fe04ee3 (arbol identico; checkout local de main atrasado) con sha256 32e72e32...9570 = S3 ChecksumSHA256 = key de la AV; LKG h3-crm-leads-buscador-1-644cf6c observado Ready/Green/Ok con AV, S3 y digests presentes. Plan version-only, rollback unico al LKG. Solo hallazgos info (clase C autorizada por el humano en resolution-01; AC-7(a) requiere habilitar el asistente fuera del Harness). Evidencia: evidence/CRM-ASISTENTE-MCP-1/reviewer/candidate_review-01.json. Siguiente: Human Gate.
- 2026-12-21 (deployer, other-202612211804-deployer-sup42839a): DECISION: cutover version-only de CRM-ASISTENTE-MCP-1 ejecutado tras el Human Gate (approval-01). Preflight inmediato PASS (cuenta/region DEV, env Ready/Green/Ok en el LKG, AV, S3 checksum y digests candidate+LKG presentes, Promote deshabilitado). Un unico update-environment a h3-crm-asistente-mcp-1-5508e1c-domainlocked-r1 aceptado 18:07:28Z; EB completo en 34 s y salud Ok 18:09:11Z; VersionLabel exacta con Ready/Green/Ok en dos lecturas; sin errores en eventos. El asistente nace apagado (AC-7 requiere habilitarlo fuera del Harness). Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/deployment-01.json. Siguiente: transition deploy_succeeded -> VERIFYING (mismo rol).

## Bloqueos
- Ninguno.
