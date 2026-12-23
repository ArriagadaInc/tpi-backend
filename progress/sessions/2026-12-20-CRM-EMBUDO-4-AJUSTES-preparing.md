# Sesion archivada: CRM-EMBUDO-4-AJUSTES-preparing

- Archivada: 2026-12-20T17:30:25Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-EMBUDO-4-AJUSTES
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: merged_deploy (MERGING -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-20T17:15:59Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-20-CRM-EMBUDO-4-AJUSTES-review-02.md

## Estado reciente
- 2026-12-20 (deployer, other-202612201603-deployer-sup632e4e): DECISION: AC-7 aceptado por el humano (acceptance-02, approve.py, 16:01:41Z; observaciones UX y vista Todo el stock pasan a CRM-EMBUDO-4-AJUSTES). Environment re-observado Ready/Green/Ok en h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 sin update posterior al cutover. Verificacion final registrada en evidence/CRM-EMBUDO-4-DASHBOARD/deployment/verification-02.json (AC-1..AC-7 met, PASS); se aplica `verified`.
- 2026-12-20: Tarea CRM-EMBUDO-4-DASHBOARD cerrada; resumen en tasks/completed/CRM-EMBUDO-4-DASHBOARD.yaml
- 2026-12-20 (reviewer, other-202612201646-reviewer-sup3fca9a): DECISION: review de CRM-EMBUDO-4-AJUSTES (PR #225, SHA 7cb3b75, tree 12cc8e7) REJECTED, ronda 1. CI verde en el SHA exacto (run 50651346139). AC-2..AC-5 PASS. F-1 major (AC-1/AC-6): el calculo de «Todo el stock» en el repositorio (sin early return en get_leads_ingresados/get_evolucion/get_funnel) y el fail-closed de cobertura parcial sin fechas no tienen pruebas que fallen si se revierte; agregar pruebas de integracion sin fecha_desde/fecha_hasta. F-2 minor: pista de barra invisible en filas de «Motivos de perdida» (mismo fondo --surface-muted). F-3/F-4/F-5 info. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/review-01.json.
- 2026-12-20 (developer, other-202612201650-developer-supf5ecdf): DECISION: rework de CRM-EMBUDO-4-AJUSTES ronda 1 (F-1/F-2/F-3). F-1: 4 tests de integracion en tests/integration/test_executive_dashboard_repository.py con DashboardFilters sin fechas (stock completo, evolucion, funnel solo post-corte y fail-closed pre-cutover con cobertura_parcial a nivel servicio/modelo); cada uno falla con los early return restaurados. F-2: .motivo-row .bar-track usa var(--border) + test CSS. F-3 documentado en _filters_ui_state. CI PR #225 verde en 6c92cef (6/6). Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/developer/developer-02.json.
- 2026-12-20 (reviewer, other-202612201711-reviewer-sup7f99f4): DECISION: review de CRM-EMBUDO-4-AJUSTES (PR #225, SHA 6c92cef, tree e09c0f2) APPROVED, ronda 2. CI verde en el SHA exacto (run 50653646112, 6/6; Tests con postgres:15 ejecuta las 4 pruebas de integracion nuevas). F-1 y F-2 resueltos; AC-1..AC-6 PASS con archivo:linea; AC-7 pendiente de aceptacion humana en AWS DEV. Solo hallazgos info (F-3 granularidad, F-4 tiempos preexistentes, F-5 fallos locales por BD ausente). Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/review-02.json.
- 2026-12-20 (deployer, other-202612201714-deployer-sup89a500): DECISION: PR #225 mergeado (squash, match-head 6c92cef) -> release_sha 26184e96e3b50a2c645a7606c1e8140d366e93a1, arbol e09c0f2d == arbol revisado (evidence/.../deployment/merge-01.json). Preflight DEV OK (environment Ready/Green/Ok en h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 = LKG; digests del LKG presentes en ECR; Promote deshabilitado). Publish run 50655595065 success, scan HIGH/CRITICAL = 0 en ambas imagenes. Bundle domain-locked reproducible (sha256 2008adff...), S3 content-addressed + AV h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (UNPROCESSED, --no-process). Candidate en evidence/CRM-EMBUDO-4-AJUSTES/deployment/candidate-01.json; se aplica candidate_ready (siguiente rol: Reviewer).

## Bloqueos
- Ninguno.
