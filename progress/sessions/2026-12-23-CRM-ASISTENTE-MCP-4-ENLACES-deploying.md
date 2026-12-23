# Sesion archivada: CRM-ASISTENTE-MCP-4-ENLACES-deploying

- Archivada: 2026-12-23T16:17:39Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-ASISTENTE-MCP-4-ENLACES
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-23T16:11:46Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-23-CRM-ASISTENTE-MCP-4-ENLACES-candidate-review.md

## Estado reciente
- 2026-12-23 (deployer, other-202612231421-deployer-sup0c714c): DECISION: aceptacion humana de AC-6 registrada por approve.py (approvals/acceptance-01.json, 2026-12-23T14:09:04Z, decision accepted). verification-01.json sigue PASS con AC-1..AC-5 met; se emite `verified` sin cambios en AWS.
- 2026-12-23: Tarea CRM-ASISTENTE-MCP-3-BD-REAL cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-3-BD-REAL.yaml
- 2026-12-23 (deployer, other-202612231546-deployer-sup6c9bdb): DECISION: PR #234 mergeado por merge_reviewed_pr.py (squash, SHA revisado 2240cb7); release_sha 50ef89e, release_tree 90a5271 == reviewed_tree. Evidencia: evidence/CRM-ASISTENTE-MCP-4-ENLACES/deployment/merge-01.json. El evento `merged` se resolvio como merged_non_fast_path -> BLOCKED_HUMAN (decision del workflow).
- 2026-12-23 (deployer, other-202612231549-deployer-sup02ee1d): DECISION: el humano resolvio BLOCKED_HUMAN -> PREPARING_DEPLOYMENT (resolution-01.json). Candidate de CRM-ASISTENTE-MCP-4-ENLACES armado para release 50ef89e: preflight PASS (cuenta/region, env Ready/Green/Ok en el LKG h3-crm-asistente-mcp-3-967db5f-domainlocked-r1, AV del LKG UNPROCESSED, bundle del LKG intacto en S3, digests app/caddy del LKG ACTIVE, Promote deshabilitado); publish run 51373994475 success, scan HIGH/CRITICAL = 0; bundle domain-locked sha256 48dfc9f8... reproducible (dos construcciones identicas, plantilla del commit del release, compose con api/backoffice/caddy/mcp, mcp por digest 488e4cd7...); S3 con --if-none-match y checksum verificado; AV h3-crm-asistente-mcp-4-50ef89e-domainlocked-r1 UNPROCESSED. La imagen tpi-dev-mcp no es consultable por agentes (restriccion de la tarea): riesgo declarado en la evidencia. Evidencia: evidence/CRM-ASISTENTE-MCP-4-ENLACES/deployment/candidate-01.json.
- 2026-12-23 (reviewer, other-202612231605-reviewer-supcf7539): DECISION: CANDIDATE_REVIEW APPROVED (cause null) para release 50ef89e / AV h3-crm-asistente-mcp-4-50ef89e-domainlocked-r1. Arbol 90a5271 == revisado; origin/main == release; publish run 51373994475 success en el SHA; app/caddy ACTIVE con scan sin hallazgos; bundle reconstruido de forma independiente (worktree de revision, arbol identico) sha256 48dfc9f8... == candidate; checksum S3 y SourceBundle de la AV coinciden; LKG observado Ready/Green/Ok, AV y bundle intactos, digests app/caddy ACTIVE; plan version-only y rollback unico al LKG conformes. Hallazgo minor C2: imagen mcp (candidato y LKG) no verificable por agentes, por restriccion de la tarea. Evidencia: evidence/CRM-ASISTENTE-MCP-4-ENLACES/reviewer/candidate_review-01.json.

- 2026-12-23 (deployer, other-202612231612-deployer-sup57391f): DECISION: cutover version-only ejecutado (1 intento) a h3-crm-asistente-mcp-4-50ef89e-domainlocked-r1 tras preflight PASS (env Ready/Green/Ok en el LKG, AV candidata y del LKG UNPROCESSED, digests app/caddy del LKG ACTIVE). update-environment aceptado 16:14:20Z; update completado en 34 s; env Ready/Green/Ok con VersionLabel aprobada; cadena de identidad (AV SourceBundle -> key S3 -> ChecksumSHA256) coincide; eventos sin fallos. Evidencia: evidence/CRM-ASISTENTE-MCP-4-ENLACES/deployment/deployment-01.json. Pendiente en VERIFYING: smoke, conteos de logs y salud del contenedor mcp (imagen no verificable por agentes).

## Bloqueos
- Ninguno.
