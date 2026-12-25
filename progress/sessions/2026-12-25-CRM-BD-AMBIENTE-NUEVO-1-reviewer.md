# Sesion archivada: CRM-BD-AMBIENTE-NUEVO-1-reviewer

- Archivada: 2026-12-25T14:23:56Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-BD-AMBIENTE-NUEVO-1
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-25T14:21:46Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-25-CRM-BD-AMBIENTE-NUEVO-1-developer.md

## Estado reciente
- 2026-12-23 (deployer, other-202612231922-deployer-sup5991b4): DECISION: cutover version-only aceptado a las 19:23:53Z (un unico update-environment a h3-crm-asistente-mcp-5-6c5d53f-domainlocked-r1). Preflight previo OK (cuenta, env Ready/Green/Ok en el LKG, AV y S3 checksum coinciden, digests app/caddy del LKG ACTIVE). Resultado: VersionLabel exacta + Ready/Green/Ok (salud Info -> Ok a las 19:25:53Z), sin eventos de fallo. Identidad: label -> AV SourceBundle -> S3 ChecksumSHA256 -> bundle 9f57e2e4. Advertencia: imagen mcp 420855b4... no verificable por agentes; su salud se confirma en VERIFYING. Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/deployment-01.json. Se emite `deploy_succeeded` (siguiente: VERIFYING, mismo rol).
- 2026-12-23 (deployer, other-202612231922-deployer-sup5991b4): DECISION: transicion `deploy_succeeded` aplicada (-> VERIFYING). Smoke no autenticado PASS (10 checks: sin 5xx, /leads 307 a /login, /internal/mcp-demo 404, /mcp 404, /asistente/estado 401), 8 indicadores de logs = 0 y Traceback = 0 desde 19:23:53Z, environment Ready/Green/Ok con la VersionLabel aprobada. Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/verification-01.json (AC-1..4 met; AC-5 pending_human). `verified` NO emitido: falta la aceptacion humana.
- PENDIENTE HUMANO (AC-5, como Socio o Coordinador, sin cambiar propiedades): (a) el boton «Estado actual de la cartera» responde un resumen con casos sin asignar, atraso promedio, asesores con cartera sin gestion y reuniones, sin nombres de clientes; cifras de la cartera activa (sin cerrados ni perdidos) que cuadran con /leads; (b) «desglosame la cartera por estado de <un asesor>» coincide con /leads filtrado por ese asesor; (c) «¿que asesor tiene mas citas agendadas?» coincide con las citas futuras de /agenda; (d) los enlaces «Ver lead ...» siguen abriendo la ficha, los botones sugeridos se ven completos en el celular y no hay errores 5xx. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-5`. Despues el Deployer emite `verified` (nueva verificacion con AC-5 met).
- 2026-12-23 (deployer, other-202612232153-deployer-supf2e4d9): DECISION: aceptacion humana de AC-5 registrada por approve.py (approvals/acceptance-01.json, 21:53:03Z). Relectura previa: environment Ready/Green/Ok con h3-crm-asistente-mcp-5-6c5d53f-domainlocked-r1, sin update en curso; smoke repetido (catalogs 200, login 200). Nueva verificacion con AC-1..5 met: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/verification-02.json. Se emite `verified` (-> DONE). El PENDIENTE HUMANO anterior queda resuelto.
- 2026-12-23: Tarea CRM-ASISTENTE-MCP-5-RESUMEN cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-5-RESUMEN.yaml
- 2026-12-25 (reviewer, other-202612251421-reviewer-supc43390): DECISION: REJECTED para CRM-BD-AMBIENTE-NUEVO-1, PR #238, SHA d9be6aa, tree 8ecc90a7. CI esta verde, pero: F-1 (blocker) el 001 usa format(... SET search_path = %L, 'tpi, public'), lo que deja un unico esquema "tpi, public" en vez de tpi y public (regresion de AC-2; CI 51795560871 lo detecto en a59d5d5 y la asercion se debilito en d9be6aa). F-2 (major) la prueba de integracion no verifica la lista exacta: su asercion de search_path es laxa y solo comprueba que falte DELETE, no otros permisos sobrantes. F-3 (minor) la deteccion de equivalencia en la 015 es laxa (regex, indices parciales, NULL). AC-1, AC-3, AC-4 y AC-5 PASS. Evidencia: evidence/CRM-BD-AMBIENTE-NUEVO-1/reviewer/review-01.json.

## Bloqueos
- Ninguno.
