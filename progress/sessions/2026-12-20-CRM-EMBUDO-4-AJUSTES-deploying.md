# Sesion archivada: CRM-EMBUDO-4-AJUSTES-deploying

- Archivada: 2026-12-20T17:48:08Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-EMBUDO-4-AJUSTES
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-20T17:38:51Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-20-CRM-EMBUDO-4-AJUSTES-candidate-review.md

## Estado reciente
- 2026-12-20 (reviewer, other-202612201646-reviewer-sup3fca9a): DECISION: review de CRM-EMBUDO-4-AJUSTES (PR #225, SHA 7cb3b75, tree 12cc8e7) REJECTED, ronda 1. CI verde en el SHA exacto (run 50651346139). AC-2..AC-5 PASS. F-1 major (AC-1/AC-6): el calculo de «Todo el stock» en el repositorio (sin early return en get_leads_ingresados/get_evolucion/get_funnel) y el fail-closed de cobertura parcial sin fechas no tienen pruebas que fallen si se revierte; agregar pruebas de integracion sin fecha_desde/fecha_hasta. F-2 minor: pista de barra invisible en filas de «Motivos de perdida» (mismo fondo --surface-muted). F-3/F-4/F-5 info. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/review-01.json.
- 2026-12-20 (developer, other-202612201650-developer-supf5ecdf): DECISION: rework de CRM-EMBUDO-4-AJUSTES ronda 1 (F-1/F-2/F-3). F-1: 4 tests de integracion en tests/integration/test_executive_dashboard_repository.py con DashboardFilters sin fechas (stock completo, evolucion, funnel solo post-corte y fail-closed pre-cutover con cobertura_parcial a nivel servicio/modelo); cada uno falla con los early return restaurados. F-2: .motivo-row .bar-track usa var(--border) + test CSS. F-3 documentado en _filters_ui_state. CI PR #225 verde en 6c92cef (6/6). Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/developer/developer-02.json.
- 2026-12-20 (reviewer, other-202612201711-reviewer-sup7f99f4): DECISION: review de CRM-EMBUDO-4-AJUSTES (PR #225, SHA 6c92cef, tree e09c0f2) APPROVED, ronda 2. CI verde en el SHA exacto (run 50653646112, 6/6; Tests con postgres:15 ejecuta las 4 pruebas de integracion nuevas). F-1 y F-2 resueltos; AC-1..AC-6 PASS con archivo:linea; AC-7 pendiente de aceptacion humana en AWS DEV. Solo hallazgos info (F-3 granularidad, F-4 tiempos preexistentes, F-5 fallos locales por BD ausente). Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/review-02.json.
- 2026-12-20 (deployer, other-202612201714-deployer-sup89a500): DECISION: PR #225 mergeado (squash, match-head 6c92cef) -> release_sha 26184e96e3b50a2c645a7606c1e8140d366e93a1, arbol e09c0f2d == arbol revisado (evidence/.../deployment/merge-01.json). Preflight DEV OK (environment Ready/Green/Ok en h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 = LKG; digests del LKG presentes en ECR; Promote deshabilitado). Publish run 50655595065 success, scan HIGH/CRITICAL = 0 en ambas imagenes. Bundle domain-locked reproducible (sha256 2008adff...), S3 content-addressed + AV h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (UNPROCESSED, --no-process). Candidate en evidence/CRM-EMBUDO-4-AJUSTES/deployment/candidate-01.json; se aplica candidate_ready (siguiente rol: Reviewer).
- 2026-12-20 (reviewer, other-202612201730-reviewer-supd6d947): DECISION: candidate review de CRM-EMBUDO-4-AJUSTES APPROVED (cause null). Verificado de forma independiente: arbol 26184e96 == e09c0f2d revisado y en origin/main; publish run 50655595065 success en el SHA; digests app 26a6d9ad / caddy 60e0d3d4 ACTIVE en repos IMMUTABLE, scan COMPLETE sin hallazgos; bundle reconstruido sha256 2008adff... (4917 B, solo compose, sin build ni dominio heredado); S3 ChecksumSHA256 y AV SourceBundle coinciden; LKG h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 observado Ready/Green/Ok, AV + S3 (acf8cbae...) + digests presentes. Plan version-only con rollback unico condicionado. 23 checks PASS, 3 hallazgos info. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/candidate_review-01.json. Siguiente: Human Gate.
- 2026-12-20 (deployer, other-202612201742-deployer-supea61b9): DECISION: cutover de CRM-EMBUDO-4-AJUSTES a tpi-backoffice-dev-green con un unico update-environment version-only a h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (aceptado 17:44:01Z, completado 17:44:35Z). Preflight PASS (cuenta/region, LKG observado h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 Ready/Green/Ok, AV candidata y del LKG, 4 digests ACTIVE en ECR, Promote deshabilitado). Final Ready/Green/Ok con VersionLabel exacta tras transicion de salud transitoria Ok->Info->Ok; cadena VersionLabel -> AV SourceBundle -> S3 ChecksumSHA256 IAit/9Uu... verificada; sin WARN/errores EB, sin rollback ni reintentos. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/deployment/deployment-01.json. Se aplica deploy_succeeded (siguiente: VERIFYING, smoke y observabilidad).

## Bloqueos
- Ninguno.
