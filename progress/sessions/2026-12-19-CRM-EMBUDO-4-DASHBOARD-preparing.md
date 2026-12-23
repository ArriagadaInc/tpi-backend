# Sesion archivada: CRM-EMBUDO-4-DASHBOARD-preparing

- Archivada: 2026-12-19T22:28:36Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-EMBUDO-4-DASHBOARD
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: merged_deploy (MERGING -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-19T22:12:04Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-19-CRM-EMBUDO-4-DASHBOARD-review-2.md

## Estado reciente
- 2026-12-19 (deployer, other-202612192023-deployer-sup5c22cd): DECISION: el humano acepto AC-5 (acceptance-01, 20:22:29Z: Socio asignacion/cartera/historial, filtros/orden/paginacion y dashboard OK; Coordinador /leads OK y /dashboard 403 fail-closed segun RBAC H3.3.4). Re-observado el environment: VersionLabel aprobada, DateUpdated sin cambios, Ready/Green/Ok. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/verification-02.json (AC-1..AC-5 met). Se aplica `verified` -> DONE. Pendiente de backlog: hallazgo F-1 (assign_lead hace commit tambien al devolver False; restaurar rollback).
- 2026-12-19: Tarea CRM-CALIDAD-5-REFACTOR-DATOS cerrada; resumen en tasks/completed/CRM-CALIDAD-5-REFACTOR-DATOS.yaml
- 2026-12-19 (reviewer, other-202612192145-reviewer-supdff5fd): DECISION: CRM-EMBUDO-4-DASHBOARD PR #224 en 78a83bb (tree 3aa0914) REJECTED, ronda 1. CI verde en el SHA exacto. Hallazgo major F-1: el embudo cuenta leads que visitaron exactamente cada estado, no los que alcanzaron la etapa o una posterior; con los saltos permitidos (asignado -> reunion_agendada, Socio a cualquier destino) la tasa paso a paso puede superar 100 % y la acumulada no es monotona; faltan pruebas de salto. Minor F-2 (estado vacio de Motivos inalcanzable: siempre 6 filas 0/0) y F-3 (prueba de doble codigo legacy+canonico en el mismo lead). Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/review-01.json.
- 2026-12-19 (developer, other-202612192149-developer-sup99acdb): retrabajo R1 de CRM-EMBUDO-4-DASHBOARD. DECISION: F-1 corregido contando por etapa los leads cuya etapa progresiva maxima alcanzada es esa o una posterior (n no creciente, step_rate <= 100 %, acumulada monotona); F-2 devuelve [] sin perdidos (estado vacio); F-3 cubre doble codigo legacy+canonico en el mismo lead. Tests nuevos: test_build_funnel_stages_skipped_stage_is_monotonic, test_motivos_perdida_empty_when_no_lost_leads. ruff/black/mypy verdes; CI verde en 1ebcda1. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/developer/developer-02.json.
- 2026-12-19 (reviewer, other-202612192207-reviewer-supd98b7e): DECISION: CRM-EMBUDO-4-DASHBOARD PR #224 en 1ebcda1 (tree 209ecd8) APPROVED, ronda 2. CI verde en el SHA exacto (run 50544767081). F-1/F-2/F-3 de review-01 resueltos con pruebas que fallan sin el arreglo; AC-1..AC-6 verificados criterio por criterio; AC-7 queda para la verificacion humana en AWS DEV. Riesgo informativo: render en el limite de 20 consultas. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/review-02.json.
- 2026-12-19 (deployer, other-202612192210-deployer-supcaa743): DECISION: CRM-EMBUDO-4-DASHBOARD mergeado (PR #224, squash, release_sha 1773220, tree 209ecd8 == reviewed_tree). Publish run 50546414674 OK, scan HIGH/CRITICAL = 0 en ambas imagenes. Bundle domain-locked reproducible (sha256 acf8cbae...), S3 content-addressed + AV h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 (UNPROCESSED). LKG por observacion: h3-crm-calidad-5-refactor-datos-4e4b6a8-domainlocked-r1 (digests presentes en ECR). Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/deployment/merge-01.json y candidate-01.json.

## Bloqueos
- Ninguno.
