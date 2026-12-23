# Sesion archivada: CRM-ASISTENTE-MCP-2-AJUSTES-reviewer-candidate

- Archivada: 2026-12-21T20:32:43Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-ASISTENTE-MCP-2-AJUSTES
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-21T20:26:48Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-ASISTENTE-MCP-2-AJUSTES-deployer-prepare.md

## Estado reciente
- [HISTORICO, CRM-ASISTENTE-MCP-1, ya cerrada con acceptance-02] PAQUETE DE VERIFICACION HUMANA (esperando `approve.py accept`): el asistente esta APAGADO en DEV (version-only). Para AC-7(a)(b) el humano debe habilitar ASSISTANT_ENABLED=true y la clave del LLM como propiedades de entorno de EB (fuera del Harness) y verificar en 1366/768/375 px, claro y oscuro: (a) Socio y Coordinador ven la burbuja, el cerebro palpita y DeepSeek responde con badges MCP; (b) Runner no ve la burbuja y POST /asistente/preguntar = 403; (c) /internal/mcp-demo = 404 (ya comprobado por el Deployer); (d) 0 5xx / 0 Tracebacks. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-3,AC-4,AC-5,AC-7` (o rechazo si hay defectos). Despues el Deployer aplica `verified`.
- 2026-12-21 (deployer, other-202612211916-deployer-supf5f131): DECISION: aceptacion humana presente (acceptance-02, AC-3/4/5/7 accepted por approve.py). Re-observacion tras las dos actualizaciones de configuracion humanas (18:42 y 18:48 UTC): VersionLabel exacta, Ready/Green/Ok, eventos EB sin errores; 8 indicadores de logs = 0 y Traceback = 0 desde 18:07:16Z; /internal/mcp-demo = 404 y /asistente/* sin sesion = 401 con el asistente habilitado. Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/verification-02.json (PASS, AC-1..7 met). Siguiente: transition verified -> DONE.
- 2026-12-21: Tarea CRM-ASISTENTE-MCP-1 cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-1.yaml
- 2026-12-21 (reviewer, other-202612212007-reviewer-sup297ea9): DECISION: review APPROVED de CRM-ASISTENTE-MCP-2-AJUSTES (PR #230, SHA deed1b6, tree 2b37086). La evidencia review-01.json ya existia (sesion reviewer anterior detenida antes de la transicion); se contrasto con Git y el PR (head y arbol identicos), el CI run 50884423044 (6/6 verde en el SHA exacto) y el codigo (SVG Variante A exacto, panel antes de fab, pre-line, reduced-motion, sin innerHTML/style/!important; 45 pruebas del asistente pasan). Hallazgos solo minor/info (R-1 cursiva con '*' aritmetico, R-2 '#' sin espacio, R-3 EOF). Siguiente: review_approve -> REVIEW_APPROVED (rol deployer).
- 2026-12-21 (deployer, other-202612212008-deployer-sup5f8140): DECISION: merge del PR #230 (squash, match-head-commit deed1b6) -> release_sha 926c04f, arbol 2b37086 == reviewed_tree; evidencia deployment/merge-01.json. Preparacion: preflight PASS (cuenta 821656895812, EB Ready/Green/Ok con LKG observado h3-crm-asistente-mcp-1-5508e1c-domainlocked-r1, AV y digests del LKG presentes, Promote deshabilitado). Publish ECR run 50888734332 (success; scan HIGH/CRITICAL = 0 en app y caddy), bundle domain-locked 4913a705... reproducible (template tomado del commit del release, el checkout local esta atrasado), S3 content-addressed + AV h3-crm-asistente-mcp-2-926c04f-domainlocked-r1 (UNPROCESSED). Evidencia: deployment/candidate-01.json. Siguiente: candidate_ready (-> CANDIDATE_REVIEW, rol reviewer).
- 2026-12-21 (reviewer, other-202612212027-reviewer-sup5512e5): DECISION: candidate_review APPROVED (cause null) de release 926c04f / AV h3-crm-asistente-mcp-2-926c04f-domainlocked-r1. Verificado: arbol release == reviewed_tree 2b37086, release en origin/main, publish run 50888734332 success en el SHA; digests app 325bab3c / caddy 1627a564 ACTIVE con scan COMPLETE sin hallazgos; bundle reconstruido de forma independiente (worktree deed1b6, identico al release) sha256 4913a705... igual; S3 ChecksumSHA256 y SourceBundle del AV coinciden; LKG h3-crm-asistente-mcp-1-5508e1c observado Ready/Green/Ok, AV, bundle y digests presentes; plan version-only y rollback unico al LKG condicionado. Hallazgos solo info (C-1 checkout local de main atrasado, C-2 flag IMMUTABLE no re-observado, C-3 sin dry-run). Evidencia: reviewer/candidate_review-01.json. Siguiente: candidate_approve -> WAITING_HUMAN_APPROVAL (humano: approve.py gate).

## Bloqueos
- Ninguno.
