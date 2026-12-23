# Sesion archivada: CRM-EMBUDO-4-AJUSTES-developer-rework

- Archivada: 2026-12-20T17:10:59Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-4-AJUSTES
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: resume_development (REVIEW_REJECTED -> DEVELOPING)
- Actualizado: 2026-12-20T16:51:18Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-20-CRM-EMBUDO-4-AJUSTES-review.md

## Estado reciente
- 2026-12-20 (deployer, other-202612200526-deployer-sup41b590): DECISION: cutover version-only de CRM-EMBUDO-4-DASHBOARD ejecutado tras Human Gate (approval-01 coincide con candidate-01). Preflight PASS (cuenta 821656895812, environment Ready/Green/Ok con LKG h3-crm-calidad-5-..., AV/S3/digests en ECR, Promote deshabilitado). Un unico update-environment a h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 aceptado 05:28:52Z, completado 05:29:30Z; Ready/Green/Ok estable, cadena VersionLabel -> AV -> S3 checksum coincide, eventos solo INFO. Sin rollback. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/deployment/deployment-01.json. Pendiente en VERIFYING: smoke, conteos de logs y AC-7 humano.
- 2026-12-20 (deployer, other-202612200526-deployer-sup41b590): DECISION: VERIFYING de CRM-EMBUDO-4-DASHBOARD PASS en infraestructura (deploy_succeeded aplicado). Smoke sin credenciales: public 200, login 200, catalogs 200, /leads 307 -> /login, /dashboard sin sesion 403, css 200, sin dominio legacy. Logs (solo conteos desde 05:28:52Z): 8 indicadores = 0 (fuertes y debil), Traceback = 0. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/deployment/verification-01.json (AC-1..AC-6 met, AC-7 pending_human). Pendiente: aceptacion humana AC-7 (`python scripts/harness/approve.py accept --decision accept --criteria AC-7`): con sesion de Socio en AWS DEV a 1366, 768 y 375 px (claro y oscuro) comprobar embudo secuencial de 8 estados con Perdido y desplegable de transiciones; tarjeta Motivos de perdida con destaque de "pidio no ser contactado"; Casos por estado en orden del embudo con ceros y subtitulo de Cartera activa; 0 px de desborde horizontal; Coordinador recibe 403 en /dashboard. Despues el Deployer registra `verified`.
- 2026-12-20 (deployer, other-202612201603-deployer-sup632e4e): DECISION: AC-7 aceptado por el humano (acceptance-02, approve.py, 16:01:41Z; observaciones UX y vista Todo el stock pasan a CRM-EMBUDO-4-AJUSTES). Environment re-observado Ready/Green/Ok en h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 sin update posterior al cutover. Verificacion final registrada en evidence/CRM-EMBUDO-4-DASHBOARD/deployment/verification-02.json (AC-1..AC-7 met, PASS); se aplica `verified`.
- 2026-12-20: Tarea CRM-EMBUDO-4-DASHBOARD cerrada; resumen en tasks/completed/CRM-EMBUDO-4-DASHBOARD.yaml
- 2026-12-20 (reviewer, other-202612201646-reviewer-sup3fca9a): DECISION: review de CRM-EMBUDO-4-AJUSTES (PR #225, SHA 7cb3b75, tree 12cc8e7) REJECTED, ronda 1. CI verde en el SHA exacto (run 50651346139). AC-2..AC-5 PASS. F-1 major (AC-1/AC-6): el calculo de «Todo el stock» en el repositorio (sin early return en get_leads_ingresados/get_evolucion/get_funnel) y el fail-closed de cobertura parcial sin fechas no tienen pruebas que fallen si se revierte; agregar pruebas de integracion sin fecha_desde/fecha_hasta. F-2 minor: pista de barra invisible en filas de «Motivos de perdida» (mismo fondo --surface-muted). F-3/F-4/F-5 info. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/review-01.json.
- 2026-12-20 (developer, other-202612201650-developer-supf5ecdf): DECISION: rework de CRM-EMBUDO-4-AJUSTES ronda 1 (F-1/F-2/F-3). F-1: 4 tests de integracion en tests/integration/test_executive_dashboard_repository.py con DashboardFilters sin fechas (stock completo, evolucion, funnel solo post-corte y fail-closed pre-cutover con cobertura_parcial a nivel servicio/modelo); cada uno falla con los early return restaurados. F-2: .motivo-row .bar-track usa var(--border) + test CSS. F-3 documentado en _filters_ui_state. CI PR #225 verde en 6c92cef (6/6). Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/developer/developer-02.json.

## Bloqueos
- Ninguno.
