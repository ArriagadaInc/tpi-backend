# Sesion archivada: CRM-ASISTENTE-MCP-1-reviewer-r2

- Archivada: 2026-12-21T16:52:01Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-ASISTENTE-MCP-1
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-21T16:49:48Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-ASISTENTE-MCP-1-developer-r1.md

## Estado reciente
- PAQUETE DE VERIFICACION HUMANA (pendiente): el humano debe comprobar en AWS DEV con sesion, sobre los 10.100+ leads: (a) buscar "50.002" y "50002" devuelve solo leads cuyo RUT parte por 50002; (b) buscar "14" no devuelve leads ajenos; (c) "Maria Rojas" y "Perez" encuentran "María" y "Pérez", y la multi-palabra funciona en cualquier orden; (d) orden por Edad (Descendente = mayores primero, Ascendente = menores primero) y por RUT (orden numerico) sin 5xx, sin Traceback y en menos de 2 s; ademas etiqueta "Buscar por nombre o RUT" y filtros AFP/Estado/Fechas intactos. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-5`. Despues el Deployer aplica `verified`.
- 2026-12-21 (deployer, other-202612211356-deployer-supd32084): DECISION: aceptacion humana registrada (acceptance-01: AC-1, AC-2, AC-3, AC-5 accepted, 13:55:06Z). Reconfirmado read-only: environment Ready/Green/Ok con VersionLabel h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 (DateUpdated sin cambios) y smoke publico 200. Sin escrituras AWS. Evidencia final: evidence/CRM-LEADS-BUSCADOR-1/deployment/verification-02.json (todos los AC met). Siguiente: `verified` (-> DONE).
- 2026-12-21: Tarea CRM-LEADS-BUSCADOR-1 cerrada; resumen en tasks/completed/CRM-LEADS-BUSCADOR-1.yaml
- 2026-12-21 (reviewer, other-202612211619-reviewer-sup549a0d): DECISION: CRM-ASISTENTE-MCP-1 REJECTED en SHA 96578ca (tree ac78b0d, PR #229, CI run 50842227261 verde 6/6). Majors: R1-F1 X-TPI-User-Role nunca se propaga del usuario al cliente MCP; R1-F2 respuestas MCP/LLM malformadas (JSON invalido, choices no dict) terminan en HTTP 500; R1-F3 falta prueba del 404 por peer no-loopback; R1-F4 sin prueba no-XSS y prueba de no-fuga de secretos vacua. Minors: pruebas de longitud/Runner POST/timeout, historial duplicado en asistente.js, salida --json de auditoria CSS no adjunta. Evidencia: evidence/CRM-ASISTENTE-MCP-1/reviewer/review-01.json. Siguiente: Developer (rework ronda 1).
- 2026-12-21 (developer, other-202612211626-developer-sup456749): DECISION: rework ronda 1 de CRM-ASISTENTE-MCP-1 en SHA fe04ee3 (PR #229). Corregidos R1-F1..F8: propagacion del rol al transporte MCP (X-TPI-User-Role), parseo JSON/SSE envuelto en McpProtocolError + validacion de choices[0], pruebas de 404 no-loopback y 127.0.0.1, no-fuga de secretos y no-XSS, 400 por longitud/403 Runner POST/timeout, historial del widget sin turno duplicado, salida --json de auditoria CSS adjunta y rechazo de valores no finitos. CI verde 6/6 en el SHA exacto. Evidencia: evidence/CRM-ASISTENTE-MCP-1/developer/developer-02.json. Siguiente: Reviewer (revision ronda 2).
- 2026-12-21 (reviewer, other-202612211649-reviewer-sup12f9e3): DECISION: CRM-ASISTENTE-MCP-1 APPROVED en SHA fe04ee3 (tree a4a6700, PR #229, CI run 50848624828 verde 6/6 en el SHA exacto). R1-F1..F8 verificados como resueltos en codigo y pruebas; 73 pruebas afectadas pasan en local (--no-cov); alcance clase C intacto. Solo hallazgos info (token MCP efimero asume un worker; no-XSS visual queda a verificacion humana). AC-7 pendiente de verificacion humana en AWS DEV. Evidencia: evidence/CRM-ASISTENTE-MCP-1/reviewer/review-02.json. Siguiente: merge (Deployer).

## Bloqueos
- Ninguno.
