# Sesion archivada: CRM-ASISTENTE-MCP-5-RESUMEN-deploying

- Archivada: 2026-12-23T19:27:57Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-ASISTENTE-MCP-5-RESUMEN
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-23T19:21:25Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-23-CRM-ASISTENTE-MCP-5-RESUMEN-candidate-review.md

## Estado reciente
- (Resuelto, ya aceptado) PENDIENTE HUMANO (AC-6, como Socio o Coordinador, sin cambiar propiedades): (a) «proximas reuniones» trae las de hoy en adelante, coherentes con /agenda; (b) «principales motivos de perdida» sin fechas, cuenta todo el historial y coincide con el dashboard; (c) «3 leads mas recientes» muestra enlaces «Ver lead ...» que abren la ficha en otra pestana con la conversacion intacta, sin nombres en el chat, y fechas coherentes con /leads; (d) sin errores 5xx. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-6`. Despues el Deployer emite `verified`.
- 2026-12-23: Tarea CRM-ASISTENTE-MCP-4-ENLACES cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-4-ENLACES.yaml
- 2026-12-23 (deployer, other-202612231833-deployer-sup6aa4ae): DECISION: PR #236 mergeado por merge_reviewed_pr.py (squash, match-head-commit efb01ad). release_sha 6c5d53fb190bd3caec6fcfca521f0415896a66c9; release_tree == reviewed_tree (e56d024a...). Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/merge-01.json. Se emite `merged`.
- 2026-12-23 (deployer, other-202612231836-deployer-sup837994): DECISION: candidate listo. Release 6c5d53f; publish run 51408891918 success (scan app/caddy sin HIGH/CRITICAL); bundle domain-locked sha256 9f57e2e4... reproducible (compose con api, backoffice, caddy y mcp, plantilla del commit del release); S3 content-addressed + AV h3-crm-asistente-mcp-5-6c5d53f-domainlocked-r1 (UNPROCESSED); LKG observado = h3-crm-asistente-mcp-4-50ef89e-domainlocked-r1 (app y caddy presentes en ECR). Riesgo: la imagen tpi-dev-mcp 420855b4... no es verificable por agentes. Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/candidate-01.json. Se emite `candidate_ready` (siguiente rol: Reviewer).
- 2026-12-23 (reviewer, other-202612231909-reviewer-sup2bf61e): DECISION: candidate APPROVED. Verificado de forma independiente: release_tree == reviewed_tree (e56d024a), 6c5d53f en origin/main, publish run 51408891918 success en el SHA; app/caddy ACTIVE en repos IMMUTABLE, scans sin hallazgos; bundle reconstruido con el worktree de revision = 9f57e2e4... (7035 bytes) == S3 ChecksumSHA256 == AV SourceBundle; LKG h3-crm-asistente-mcp-4-50ef89e observado Ready/Green/Ok, AV y bundle intactos, digests app/caddy presentes. Hallazgos: C1 info (checkout raiz atrasado), C2 minor (imagen mcp no verificable por agentes). Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/reviewer/candidate_review-01.json. Se emite `candidate_approve` (siguiente: Human Gate).
- 2026-12-23 (deployer, other-202612231922-deployer-sup5991b4): DECISION: cutover version-only aceptado a las 19:23:53Z (un unico update-environment a h3-crm-asistente-mcp-5-6c5d53f-domainlocked-r1). Preflight previo OK (cuenta, env Ready/Green/Ok en el LKG, AV y S3 checksum coinciden, digests app/caddy del LKG ACTIVE). Resultado: VersionLabel exacta + Ready/Green/Ok (salud Info -> Ok a las 19:25:53Z), sin eventos de fallo. Identidad: label -> AV SourceBundle -> S3 ChecksumSHA256 -> bundle 9f57e2e4. Advertencia: imagen mcp 420855b4... no verificable por agentes; su salud se confirma en VERIFYING. Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/deployment-01.json. Se emite `deploy_succeeded` (siguiente: VERIFYING, mismo rol).

## Bloqueos
- Ninguno.
