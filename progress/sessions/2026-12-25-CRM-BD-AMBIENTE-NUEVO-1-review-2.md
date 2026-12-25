# Sesion archivada: CRM-BD-AMBIENTE-NUEVO-1-review-2

- Archivada: 2026-12-25T14:46:46Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-BD-AMBIENTE-NUEVO-1
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-25T14:44:42Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-25-CRM-BD-AMBIENTE-NUEVO-1-developer-2.md

## Estado reciente
- 2026-12-23 (deployer, other-202612231922-deployer-sup5991b4): DECISION: transicion `deploy_succeeded` aplicada (-> VERIFYING). Smoke no autenticado PASS (10 checks: sin 5xx, /leads 307 a /login, /internal/mcp-demo 404, /mcp 404, /asistente/estado 401), 8 indicadores de logs = 0 y Traceback = 0 desde 19:23:53Z, environment Ready/Green/Ok con la VersionLabel aprobada. Evidencia: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/verification-01.json (AC-1..4 met; AC-5 pending_human). `verified` NO emitido: falta la aceptacion humana.
- PENDIENTE HUMANO (AC-5, como Socio o Coordinador, sin cambiar propiedades): (a) el boton «Estado actual de la cartera» responde un resumen con casos sin asignar, atraso promedio, asesores con cartera sin gestion y reuniones, sin nombres de clientes; cifras de la cartera activa (sin cerrados ni perdidos) que cuadran con /leads; (b) «desglosame la cartera por estado de <un asesor>» coincide con /leads filtrado por ese asesor; (c) «¿que asesor tiene mas citas agendadas?» coincide con las citas futuras de /agenda; (d) los enlaces «Ver lead ...» siguen abriendo la ficha, los botones sugeridos se ven completos en el celular y no hay errores 5xx. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-5`. Despues el Deployer emite `verified` (nueva verificacion con AC-5 met).
- 2026-12-23 (deployer, other-202612232153-deployer-supf2e4d9): DECISION: aceptacion humana de AC-5 registrada por approve.py (approvals/acceptance-01.json, 21:53:03Z). Relectura previa: environment Ready/Green/Ok con h3-crm-asistente-mcp-5-6c5d53f-domainlocked-r1, sin update en curso; smoke repetido (catalogs 200, login 200). Nueva verificacion con AC-1..5 met: evidence/CRM-ASISTENTE-MCP-5-RESUMEN/deployment/verification-02.json. Se emite `verified` (-> DONE). El PENDIENTE HUMANO anterior queda resuelto.
- 2026-12-23: Tarea CRM-ASISTENTE-MCP-5-RESUMEN cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-5-RESUMEN.yaml
- 2026-12-25 (reviewer, other-202612251421-reviewer-supc43390): DECISION: REJECTED para CRM-BD-AMBIENTE-NUEVO-1, PR #238, SHA d9be6aa, tree 8ecc90a7. CI esta verde, pero: F-1 (blocker) el 001 usa format(... SET search_path = %L, 'tpi, public'), lo que deja un unico esquema "tpi, public" en vez de tpi y public (regresion de AC-2; CI 51795560871 lo detecto en a59d5d5 y la asercion se debilito en d9be6aa). F-2 (major) la prueba de integracion no verifica la lista exacta: su asercion de search_path es laxa y solo comprueba que falte DELETE, no otros permisos sobrantes. F-3 (minor) la deteccion de equivalencia en la 015 es laxa (regex, indices parciales, NULL). AC-1, AC-3, AC-4 y AC-5 PASS. Evidencia: evidence/CRM-BD-AMBIENTE-NUEVO-1/reviewer/review-01.json.
- 2026-12-25 (reviewer, other-202612251444-reviewer-sup651ef3): DECISION: APPROVED para CRM-BD-AMBIENTE-NUEVO-1 (ronda 1 de rework), PR #238, SHA 95fb5f0, tree 0d762c0e. Los hallazgos F-1..F-3 de la ronda anterior estan corregidos. El search_path usa %I, %I. La integracion compara el conjunto exacto de privilegios por tabla y la entrada exacta search_path=tpi, public. La 015 compara la expresion exacta, exige indice no parcial y btree, y aborta si el nombre existe y no es indice. CI 51800448713: 3239 passed, cobertura 91.84 %, y las 9 pruebas de integracion nuevas en PASSED, no saltadas. AC-1..AC-5 PASS; solo hay hallazgos info. Evidencia: evidence/CRM-BD-AMBIENTE-NUEVO-1/reviewer/review-02.json.

## Bloqueos
- Ninguno.
