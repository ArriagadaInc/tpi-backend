# Sesion archivada: CRM-EMBUDO-4-AJUSTES-verifying

- Archivada: 2026-12-20T17:51:08Z
- Estado: VERIFYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: VERIFYING (rol: deployer)
- Tarea: CRM-EMBUDO-4-AJUSTES
- Proximo paso: Deployer: observabilidad + smoke; si hay criterios humanos esperar approve.py accept; verified o verify_failed
- Ultima transicion: deploy_succeeded (DEPLOYING -> VERIFYING)
- Actualizado: 2026-12-20T17:48:14Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-20-CRM-EMBUDO-4-AJUSTES-deploying.md

## Estado reciente
- 2026-12-20 (developer, other-202612201650-developer-supf5ecdf): DECISION: rework de CRM-EMBUDO-4-AJUSTES ronda 1 (F-1/F-2/F-3). F-1: 4 tests de integracion en tests/integration/test_executive_dashboard_repository.py con DashboardFilters sin fechas (stock completo, evolucion, funnel solo post-corte y fail-closed pre-cutover con cobertura_parcial a nivel servicio/modelo); cada uno falla con los early return restaurados. F-2: .motivo-row .bar-track usa var(--border) + test CSS. F-3 documentado en _filters_ui_state. CI PR #225 verde en 6c92cef (6/6). Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/developer/developer-02.json.
- 2026-12-20 (reviewer, other-202612201711-reviewer-sup7f99f4): DECISION: review de CRM-EMBUDO-4-AJUSTES (PR #225, SHA 6c92cef, tree e09c0f2) APPROVED, ronda 2. CI verde en el SHA exacto (run 50653646112, 6/6; Tests con postgres:15 ejecuta las 4 pruebas de integracion nuevas). F-1 y F-2 resueltos; AC-1..AC-6 PASS con archivo:linea; AC-7 pendiente de aceptacion humana en AWS DEV. Solo hallazgos info (F-3 granularidad, F-4 tiempos preexistentes, F-5 fallos locales por BD ausente). Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/review-02.json.
- 2026-12-20 (deployer, other-202612201714-deployer-sup89a500): DECISION: PR #225 mergeado (squash, match-head 6c92cef) -> release_sha 26184e96e3b50a2c645a7606c1e8140d366e93a1, arbol e09c0f2d == arbol revisado (evidence/.../deployment/merge-01.json). Preflight DEV OK (environment Ready/Green/Ok en h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 = LKG; digests del LKG presentes en ECR; Promote deshabilitado). Publish run 50655595065 success, scan HIGH/CRITICAL = 0 en ambas imagenes. Bundle domain-locked reproducible (sha256 2008adff...), S3 content-addressed + AV h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (UNPROCESSED, --no-process). Candidate en evidence/CRM-EMBUDO-4-AJUSTES/deployment/candidate-01.json; se aplica candidate_ready (siguiente rol: Reviewer).
- 2026-12-20 (reviewer, other-202612201730-reviewer-supd6d947): DECISION: candidate review de CRM-EMBUDO-4-AJUSTES APPROVED (cause null). Verificado de forma independiente: arbol 26184e96 == e09c0f2d revisado y en origin/main; publish run 50655595065 success en el SHA; digests app 26a6d9ad / caddy 60e0d3d4 ACTIVE en repos IMMUTABLE, scan COMPLETE sin hallazgos; bundle reconstruido sha256 2008adff... (4917 B, solo compose, sin build ni dominio heredado); S3 ChecksumSHA256 y AV SourceBundle coinciden; LKG h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 observado Ready/Green/Ok, AV + S3 (acf8cbae...) + digests presentes. Plan version-only con rollback unico condicionado. 23 checks PASS, 3 hallazgos info. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/candidate_review-01.json. Siguiente: Human Gate.
- 2026-12-20 (deployer, other-202612201742-deployer-supea61b9): DECISION: cutover de CRM-EMBUDO-4-AJUSTES a tpi-backoffice-dev-green con un unico update-environment version-only a h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (aceptado 17:44:01Z, completado 17:44:35Z). Preflight PASS (cuenta/region, LKG observado h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 Ready/Green/Ok, AV candidata y del LKG, 4 digests ACTIVE en ECR, Promote deshabilitado). Final Ready/Green/Ok con VersionLabel exacta tras transicion de salud transitoria Ok->Info->Ok; cadena VersionLabel -> AV SourceBundle -> S3 ChecksumSHA256 IAit/9Uu... verificada; sin WARN/errores EB, sin rollback ni reintentos. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/deployment/deployment-01.json. Se aplica deploy_succeeded (siguiente: VERIFYING, smoke y observabilidad).
- 2026-12-20 (deployer, other-202612201742-deployer-supea61b9): DECISION: VERIFYING de CRM-EMBUDO-4-AJUSTES, verificacion tecnica PASS (evidence/CRM-EMBUDO-4-AJUSTES/deployment/verification-01.json). Smoke sin credenciales PASS (public 200, login 200, catalogs 200, /leads 307 a /login, /dashboard sin sesion 403 fail-closed, css 200, sin dominio legacy). Conteos de logs desde 17:44:01Z: 0 en todos los indicadores fuertes y debiles y 0 Traceback; clasificacion sin coincidencias. Sin escrituras AWS ni rollback en VERIFYING.

## Paquete de aceptacion humana (VERIFYING)
- Pendiente: el humano valida en AWS DEV con sesion de Socio (tema claro y oscuro, 1366, 768 y 375 px) y ejecuta `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5,AC-7`.
- AC-1: /dashboard sin parametros muestra «Todo el stock» activo, rangos rapidos arriba (Todo el stock / Ultimo ano / Ultimos 90 dias / Ultimos 30 dias) y el funnel ya dibujado.
- AC-2: filtros detallados plegados en la vista limpia y abiertos con un filtro avanzado o fechas personalizadas; confirmar F-3 (granularidad sola no abre el desplegable).
- AC-3: barras del funnel visibles y alineadas en los 3 anchos; barra de Perdido en rojo.
- AC-4: barras horizontales en «Motivos de perdida»; «pidio no ser contactado» destacado en danger.
- AC-5: Nuevo = 100 % de la cohorte; tasas paso a paso <= 100 %.
- AC-7: 0 px de desborde horizontal y armonia visual en los 3 anchos.
- Tras la aceptacion el Deployer aplica `verified` (VERIFYING -> DONE). Vigilar 5xx en /dashboard (render en el limite de 20 consultas).

## Bloqueos
- Ninguno.
