# Sesion archivada: CRM-ASISTENTE-MCP-5-RESUMEN-preparing

- Archivada: 2026-12-23T18:54:48Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-ASISTENTE-MCP-5-RESUMEN
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: resolve_to_preparing (BLOCKED_HUMAN -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-23T18:35:29Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-23-CRM-ASISTENTE-MCP-5-RESUMEN-merge.md

## Estado reciente
- 2026-12-23 (deployer, other-202612231612-deployer-sup57391f): DECISION: deploy_succeeded aplicado (VERIFYING). Smoke no autenticado PASS (10 checks: publico 200, login 200, catalogs 200, /leads 307 a /login, css/js 200 con asistente.js nuevo, /internal/mcp-demo 404, /mcp 404 en ambos dominios, /asistente/estado 401, sin redirect a genialabs.cl); 8 indicadores de logs = 0 y Traceback = 0 desde 16:14:19Z; env Ready/Green/Ok con la VersionLabel aprobada. Evidencia: evidence/CRM-ASISTENTE-MCP-4-ENLACES/deployment/verification-01.json (PASS; AC-1..AC-5 met, AC-6 pending_human).
- 2026-12-23 (deployer, other-202612231631-deployer-supf14b9b): DECISION: el humano acepto AC-6 (approvals/acceptance-01.json, 16:30:54Z, creada por approve.py). Relectura: env Ready/Green/Ok con la VersionLabel aprobada y catalogs 200. Verificacion final registrada con AC-1..AC-6 met: evidence/CRM-ASISTENTE-MCP-4-ENLACES/deployment/verification-02.json; se emite `verified`.
- (Resuelto, ya aceptado) PENDIENTE HUMANO (AC-6, como Socio o Coordinador, sin cambiar propiedades): (a) «proximas reuniones» trae las de hoy en adelante, coherentes con /agenda; (b) «principales motivos de perdida» sin fechas, cuenta todo el historial y coincide con el dashboard; (c) «3 leads mas recientes» muestra enlaces «Ver lead ...» que abren la ficha en otra pestana con la conversacion intacta, sin nombres en el chat, y fechas coherentes con /leads; (d) sin errores 5xx. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-6`. Despues el Deployer emite `verified`.
- 2026-12-23: Tarea CRM-ASISTENTE-MCP-4-ENLACES cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-4-ENLACES.yaml
- 2026-12-23 (deployer, other-202612231833-deployer-sup6aa4ae): DECISION: PR #236 mergeado por merge_reviewed_pr.py (squash, match-head-commit efb01ad). release_sha 6c5d53fb190bd3caec6fcfca521f0415896a66c9; release_tree == reviewed_tree (e56d024a...). Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/merge-01.json. Se emite `merged`.
- 2026-12-23 (deployer, other-202612231836-deployer-sup837994): DECISION: candidate listo. Release 6c5d53f; publish run 51408891918 success (scan app/caddy sin HIGH/CRITICAL); bundle domain-locked sha256 9f57e2e4... reproducible (compose con api, backoffice, caddy y mcp, plantilla del commit del release); S3 content-addressed + AV h3-crm-asistente-mcp-5-6c5d53f-domainlocked-r1 (UNPROCESSED); LKG observado = h3-crm-asistente-mcp-4-50ef89e-domainlocked-r1 (app y caddy presentes en ECR). Riesgo: la imagen tpi-dev-mcp 420855b4... no es verificable por agentes. Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/candidate-01.json. Se emite `candidate_ready` (siguiente rol: Reviewer).

## Bloqueos
- Ninguno.
