# Sesion archivada: CRM-ASISTENTE-MCP-2-AJUSTES-developer

- Archivada: 2026-12-21T19:58:21Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-ASISTENTE-MCP-2-AJUSTES
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-21T19:31:06Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-ASISTENTE-MCP-1-closure.md

## Estado reciente
- 2026-12-21 (developer, other-202612211930-developer-supe436e2): implementado CRM-ASISTENTE-MCP-2-AJUSTES en deed1b656714 (PR #230, CI 6/6 verde). AC-1 texto plano (sanitize_plain_text_reply + _SYSTEM_PROMPT), AC-2 icono mayordomo Variante A en burbuja/encabezado/«Pensando...», AC-3 panel antes de fab + white-space pre-line, AC-4 pruebas (limpiador, orquestador, render widget) + auditoria CSS antes/despues identica (ninguna metrica empeora). AC-5 queda para verificacion humana en DEV. Evidencia: evidence/CRM-ASISTENTE-MCP-2-AJUSTES/developer/developer-01.json. Siguiente: submit_for_review.
- 2026-12-21 (deployer, other-202612211804-deployer-sup42839a): DECISION: cutover version-only de CRM-ASISTENTE-MCP-1 ejecutado tras el Human Gate (approval-01). Preflight inmediato PASS (cuenta/region DEV, env Ready/Green/Ok en el LKG, AV, S3 checksum y digests candidate+LKG presentes, Promote deshabilitado). Un unico update-environment a h3-crm-asistente-mcp-1-5508e1c-domainlocked-r1 aceptado 18:07:28Z; EB completo en 34 s y salud Ok 18:09:11Z; VersionLabel exacta con Ready/Green/Ok en dos lecturas; sin errores en eventos. El asistente nace apagado (AC-7 requiere habilitarlo fuera del Harness). Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/deployment-01.json. Siguiente: transition deploy_succeeded -> VERIFYING (mismo rol).
- 2026-12-21 (deployer, other-202612211804-deployer-sup42839a): DECISION: transicion `deploy_succeeded` aplicada (DEPLOYING -> VERIFYING). Verificacion automatica PASS en DEV: smoke no autenticado 11/11 (publico/login/catalogs 200, /leads 307 a /login, CSS nuevo 200, POST /internal/mcp-demo desde internet = 404, /asistente/* = 404 con flag apagado, sin redirect a dominio legacy), cadena de identidad VersionLabel -> AV -> S3 checksum -> digests OK, Ready/Green/Ok, 8 indicadores de logs = 0 y Traceback = 0. Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/verification-01.json (result PASS, AC-1/2/6 met; AC-3/4/5/7 pending_human).
- PAQUETE DE VERIFICACION HUMANA (esperando `approve.py accept`): el asistente esta APAGADO en DEV (version-only). Para AC-7(a)(b) el humano debe habilitar ASSISTANT_ENABLED=true y la clave del LLM como propiedades de entorno de EB (fuera del Harness) y verificar en 1366/768/375 px, claro y oscuro: (a) Socio y Coordinador ven la burbuja, el cerebro palpita y DeepSeek responde con badges MCP; (b) Runner no ve la burbuja y POST /asistente/preguntar = 403; (c) /internal/mcp-demo = 404 (ya comprobado por el Deployer); (d) 0 5xx / 0 Tracebacks. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-3,AC-4,AC-5,AC-7` (o rechazo si hay defectos). Despues el Deployer aplica `verified`.
- 2026-12-21 (deployer, other-202612211916-deployer-supf5f131): DECISION: aceptacion humana presente (acceptance-02, AC-3/4/5/7 accepted por approve.py). Re-observacion tras las dos actualizaciones de configuracion humanas (18:42 y 18:48 UTC): VersionLabel exacta, Ready/Green/Ok, eventos EB sin errores; 8 indicadores de logs = 0 y Traceback = 0 desde 18:07:16Z; /internal/mcp-demo = 404 y /asistente/* sin sesion = 401 con el asistente habilitado. Evidencia: evidence/CRM-ASISTENTE-MCP-1/deployment/verification-02.json (PASS, AC-1..7 met). Siguiente: transition verified -> DONE.
- 2026-12-21: Tarea CRM-ASISTENTE-MCP-1 cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-1.yaml

## Bloqueos
- Ninguno.
