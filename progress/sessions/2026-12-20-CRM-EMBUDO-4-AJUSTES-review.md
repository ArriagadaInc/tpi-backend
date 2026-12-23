# Sesion archivada: CRM-EMBUDO-4-AJUSTES-review

- Archivada: 2026-12-20T16:50:09Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-EMBUDO-4-AJUSTES
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-20T16:47:02Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-20-CRM-EMBUDO-4-AJUSTES-developer.md

## Estado reciente
- 2026-12-19 (reviewer, other-202612192228-reviewer-sup4fc542): DECISION: candidate de CRM-EMBUDO-4-DASHBOARD APPROVED (cause null). Arbol release 1773220 == reviewed 209ecd8, punta de origin/main; publish run 50546414674 success en el SHA; digests ACTIVE con scan HIGH/CRITICAL 0; bundle reconstruido independientemente con sha256 acf8cbae... identico; S3 ChecksumSHA256 y AV SourceBundle coinciden; LKG h3-crm-calidad-5-...-r1 observado Ready/Green/Ok con AV, bundle y digests presentes; plan version-only con rollback unico al LKG. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/candidate_review-01.json. Siguiente: Human Gate.
- 2026-12-20 (deployer, other-202612200526-deployer-sup41b590): DECISION: cutover version-only de CRM-EMBUDO-4-DASHBOARD ejecutado tras Human Gate (approval-01 coincide con candidate-01). Preflight PASS (cuenta 821656895812, environment Ready/Green/Ok con LKG h3-crm-calidad-5-..., AV/S3/digests en ECR, Promote deshabilitado). Un unico update-environment a h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 aceptado 05:28:52Z, completado 05:29:30Z; Ready/Green/Ok estable, cadena VersionLabel -> AV -> S3 checksum coincide, eventos solo INFO. Sin rollback. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/deployment/deployment-01.json. Pendiente en VERIFYING: smoke, conteos de logs y AC-7 humano.
- 2026-12-20 (deployer, other-202612200526-deployer-sup41b590): DECISION: VERIFYING de CRM-EMBUDO-4-DASHBOARD PASS en infraestructura (deploy_succeeded aplicado). Smoke sin credenciales: public 200, login 200, catalogs 200, /leads 307 -> /login, /dashboard sin sesion 403, css 200, sin dominio legacy. Logs (solo conteos desde 05:28:52Z): 8 indicadores = 0 (fuertes y debil), Traceback = 0. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/deployment/verification-01.json (AC-1..AC-6 met, AC-7 pending_human). Pendiente: aceptacion humana AC-7 (`python scripts/harness/approve.py accept --decision accept --criteria AC-7`): con sesion de Socio en AWS DEV a 1366, 768 y 375 px (claro y oscuro) comprobar embudo secuencial de 8 estados con Perdido y desplegable de transiciones; tarjeta Motivos de perdida con destaque de "pidio no ser contactado"; Casos por estado en orden del embudo con ceros y subtitulo de Cartera activa; 0 px de desborde horizontal; Coordinador recibe 403 en /dashboard. Despues el Deployer registra `verified`.
- 2026-12-20 (deployer, other-202612201603-deployer-sup632e4e): DECISION: AC-7 aceptado por el humano (acceptance-02, approve.py, 16:01:41Z; observaciones UX y vista Todo el stock pasan a CRM-EMBUDO-4-AJUSTES). Environment re-observado Ready/Green/Ok en h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 sin update posterior al cutover. Verificacion final registrada en evidence/CRM-EMBUDO-4-DASHBOARD/deployment/verification-02.json (AC-1..AC-7 met, PASS); se aplica `verified`.
- 2026-12-20: Tarea CRM-EMBUDO-4-DASHBOARD cerrada; resumen en tasks/completed/CRM-EMBUDO-4-DASHBOARD.yaml
- 2026-12-20 (reviewer, other-202612201646-reviewer-sup3fca9a): DECISION: review de CRM-EMBUDO-4-AJUSTES (PR #225, SHA 7cb3b75, tree 12cc8e7) REJECTED, ronda 1. CI verde en el SHA exacto (run 50651346139). AC-2..AC-5 PASS. F-1 major (AC-1/AC-6): el calculo de «Todo el stock» en el repositorio (sin early return en get_leads_ingresados/get_evolucion/get_funnel) y el fail-closed de cobertura parcial sin fechas no tienen pruebas que fallen si se revierte; agregar pruebas de integracion sin fecha_desde/fecha_hasta. F-2 minor: pista de barra invisible en filas de «Motivos de perdida» (mismo fondo --surface-muted). F-3/F-4/F-5 info. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/reviewer/review-01.json.

## Bloqueos
- Ninguno.
