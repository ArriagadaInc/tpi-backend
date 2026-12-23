# Sesion archivada: CRM-ASISTENTE-MCP-2-AJUSTES-deployer-prepare

- Archivada: 2026-12-21T20:26:40Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-ASISTENTE-MCP-2-AJUSTES
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: merged_deploy (MERGING -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-21T20:09:49Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-ASISTENTE-MCP-2-AJUSTES-review.md

## Estado reciente
- 2026-12-21 (deployer, other-202612211804-deployer-sup42839a): DECISION: transicion `deploy_succeeded` aplicada (DEPLOYING -> VERIFYING). Verificacion automatica PASS en DEV: smoke no autenticado 11/11 (publico/login/catalogs 200, /leads 307 a /login, CSS nuevo 200, POST /internal/mcp-demo desde internet = 404, /asistente/* = 404 con flag apagado, sin redirect a dominio legacy), cadena de identidad VersionLabel -> AV -> S3 checksum -> digests OK, Ready/Green/Ok, 8 indicadores de logs = 0 y Traceback = 0. Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/verification-01.json (result PASS, AC-1/2/6 met; AC-3/4/5/7 pending_human).
- PAQUETE DE VERIFICACION HUMANA (esperando `approve.py accept`): el asistente esta APAGADO en DEV (version-only). Para AC-7(a)(b) el humano debe habilitar ASSISTANT_ENABLED=true y la clave del LLM como propiedades de entorno de EB (fuera del Harness) y verificar en 1366/768/375 px, claro y oscuro: (a) Socio y Coordinador ven la burbuja, el cerebro palpita y DeepSeek responde con badges MCP; (b) Runner no ve la burbuja y POST /asistente/preguntar = 403; (c) /internal/mcp-demo = 404 (ya comprobado por el Deployer); (d) 0 5xx / 0 Tracebacks. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-3,AC-4,AC-5,AC-7` (o rechazo si hay defectos). Despues el Deployer aplica `verified`.
- 2026-12-21 (deployer, other-202612211916-deployer-supf5f131): DECISION: aceptacion humana presente (acceptance-02, AC-3/4/5/7 accepted por approve.py). Re-observacion tras las dos actualizaciones de configuracion humanas (18:42 y 18:48 UTC): VersionLabel exacta, Ready/Green/Ok, eventos EB sin errores; 8 indicadores de logs = 0 y Traceback = 0 desde 18:07:16Z; /internal/mcp-demo = 404 y /asistente/* sin sesion = 401 con el asistente habilitado. Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/verification-02.json (PASS, AC-1..7 met). Siguiente: transition verified -> DONE.
- 2026-12-21: Tarea CRM-ASISTENTE-MCP-1 cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-1.yaml
- 2026-12-21 (reviewer, other-202612212007-reviewer-sup297ea9): DECISION: review APPROVED de CRM-ASISTENTE-MCP-2-AJUSTES (PR #230, SHA deed1b6, tree 2b37086). La evidencia review-01.json ya existia (sesion reviewer anterior detenida antes de la transicion); se contrasto con Git y el PR (head y arbol identicos), el CI run 50884423044 (6/6 verde en el SHA exacto) y el codigo (SVG Variante A exacto, panel antes de fab, pre-line, reduced-motion, sin innerHTML/style/!important; 45 pruebas del asistente pasan). Hallazgos solo minor/info (R-1 cursiva con '*' aritmetico, R-2 '#' sin espacio, R-3 EOF). Siguiente: review_approve -> REVIEW_APPROVED (rol deployer).
- 2026-12-21 (deployer, other-202612212008-deployer-sup5f8140): DECISION: merge del PR #230 (squash, match-head-commit deed1b6) -> release_sha 926c04f, arbol 2b37086 == reviewed_tree; evidencia deployment/merge-01.json. Preparacion: preflight PASS (cuenta 821656895812, EB Ready/Green/Ok con LKG observado h3-crm-asistente-mcp-1-5508e1c-domainlocked-r1, AV y digests del LKG presentes, Promote deshabilitado). Publish ECR run 50888734332 (success; scan HIGH/CRITICAL = 0 en app y caddy), bundle domain-locked 4913a705... reproducible (template tomado del commit del release, el checkout local esta atrasado), S3 content-addressed + AV h3-crm-asistente-mcp-2-926c04f-domainlocked-r1 (UNPROCESSED). Evidencia: deployment/candidate-01.json. Siguiente: candidate_ready (-> CANDIDATE_REVIEW, rol reviewer).

## Bloqueos
- Ninguno.
