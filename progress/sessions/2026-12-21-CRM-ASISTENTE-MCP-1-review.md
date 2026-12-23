# Sesion archivada: CRM-ASISTENTE-MCP-1-review

- Archivada: 2026-12-21T16:25:15Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-ASISTENTE-MCP-1
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-21T16:20:38Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-ASISTENTE-MCP-1-developer.md

## Estado reciente
- 2026-12-21 (deployer, other-202612211337-deployer-sup0fce10): DECISION: cutover de CRM-LEADS-BUSCADOR-1 completado (release_sha 644cf6c). Preflight corto PASS (cuenta 821656895812, environment Ready/Green/Ok sobre el LKG, AV candidata y digests app/caddy ACTIVE, ChecksumSHA256 del bundle coincide). Un unico update-environment version-only aceptado a las 13:38:34Z; update completado a las 13:39:09Z; Ready/Green/Ok con VersionLabel h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 reconfirmado ~13:42Z; eventos solo INFO. Sin option settings, sin rollback. Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/deployment-01.json. Siguiente: deploy_succeeded; luego VERIFYING (smoke, conteos de logs; AC-5 humano).
- 2026-12-21 (deployer, other-202612211337-deployer-sup0fce10): DECISION: `deploy_succeeded` aplicado (-> VERIFYING). Verificacion tecnica PASS: environment Ready/Green/Ok con VersionLabel h3-crm-leads-buscador-1-644cf6c-domainlocked-r1; cadena de identidad VersionLabel -> AV SourceBundle -> ChecksumSHA256 -> digests coherente; smoke sin credenciales 7/7 PASS (200 en publico/login/catalogs/css, /leads 307 a /login, /dashboard 403 sin sesion, sin referencias a dominios legacy); conteos de logs desde 13:38:34Z: 8 indicadores y Traceback en 0. Sin escrituras AWS en VERIFYING. Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/verification-01.json.
- PAQUETE DE VERIFICACION HUMANA (pendiente): el humano debe comprobar en AWS DEV con sesion, sobre los 10.100+ leads: (a) buscar "50.002" y "50002" devuelve solo leads cuyo RUT parte por 50002; (b) buscar "14" no devuelve leads ajenos; (c) "Maria Rojas" y "Perez" encuentran "María" y "Pérez", y la multi-palabra funciona en cualquier orden; (d) orden por Edad (Descendente = mayores primero, Ascendente = menores primero) y por RUT (orden numerico) sin 5xx, sin Traceback y en menos de 2 s; ademas etiqueta "Buscar por nombre o RUT" y filtros AFP/Estado/Fechas intactos. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-5`. Despues el Deployer aplica `verified`.
- 2026-12-21 (deployer, other-202612211356-deployer-supd32084): DECISION: aceptacion humana registrada (acceptance-01: AC-1, AC-2, AC-3, AC-5 accepted, 13:55:06Z). Reconfirmado read-only: environment Ready/Green/Ok con VersionLabel h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 (DateUpdated sin cambios) y smoke publico 200. Sin escrituras AWS. Evidencia final: evidence/CRM-LEADS-BUSCADOR-1/deployment/verification-02.json (todos los AC met). Siguiente: `verified` (-> DONE).
- 2026-12-21: Tarea CRM-LEADS-BUSCADOR-1 cerrada; resumen en tasks/completed/CRM-LEADS-BUSCADOR-1.yaml
- 2026-12-21 (reviewer, other-202612211619-reviewer-sup549a0d): DECISION: CRM-ASISTENTE-MCP-1 REJECTED en SHA 96578ca (tree ac78b0d, PR #229, CI run 50842227261 verde 6/6). Majors: R1-F1 X-TPI-User-Role nunca se propaga del usuario al cliente MCP; R1-F2 respuestas MCP/LLM malformadas (JSON invalido, choices no dict) terminan en HTTP 500; R1-F3 falta prueba del 404 por peer no-loopback; R1-F4 sin prueba no-XSS y prueba de no-fuga de secretos vacua. Minors: pruebas de longitud/Runner POST/timeout, historial duplicado en asistente.js, salida --json de auditoria CSS no adjunta. Evidencia: evidence/CRM-ASISTENTE-MCP-1/reviewer/review-01.json. Siguiente: Developer (rework ronda 1).

## Bloqueos
- Ninguno.
