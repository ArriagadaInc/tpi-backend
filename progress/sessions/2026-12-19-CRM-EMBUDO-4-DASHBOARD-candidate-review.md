# Sesion archivada: CRM-EMBUDO-4-DASHBOARD-candidate-review

- Archivada: 2026-12-19T22:32:41Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-EMBUDO-4-DASHBOARD
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-19T22:28:42Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-19-CRM-EMBUDO-4-DASHBOARD-preparing.md

## Estado reciente
- 2026-12-19: Tarea CRM-CALIDAD-5-REFACTOR-DATOS cerrada; resumen en tasks/completed/CRM-CALIDAD-5-REFACTOR-DATOS.yaml
- 2026-12-19 (reviewer, other-202612192145-reviewer-supdff5fd): DECISION: CRM-EMBUDO-4-DASHBOARD PR #224 en 78a83bb (tree 3aa0914) REJECTED, ronda 1. CI verde en el SHA exacto. Hallazgo major F-1: el embudo cuenta leads que visitaron exactamente cada estado, no los que alcanzaron la etapa o una posterior; con los saltos permitidos (asignado -> reunion_agendada, Socio a cualquier destino) la tasa paso a paso puede superar 100 % y la acumulada no es monotona; faltan pruebas de salto. Minor F-2 (estado vacio de Motivos inalcanzable: siempre 6 filas 0/0) y F-3 (prueba de doble codigo legacy+canonico en el mismo lead). Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/review-01.json.
- 2026-12-19 (developer, other-202612192149-developer-sup99acdb): retrabajo R1 de CRM-EMBUDO-4-DASHBOARD. DECISION: F-1 corregido contando por etapa los leads cuya etapa progresiva maxima alcanzada es esa o una posterior (n no creciente, step_rate <= 100 %, acumulada monotona); F-2 devuelve [] sin perdidos (estado vacio); F-3 cubre doble codigo legacy+canonico en el mismo lead. Tests nuevos: test_build_funnel_stages_skipped_stage_is_monotonic, test_motivos_perdida_empty_when_no_lost_leads. ruff/black/mypy verdes; CI verde en 1ebcda1. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/developer/developer-02.json.
- 2026-12-19 (reviewer, other-202612192207-reviewer-supd98b7e): DECISION: CRM-EMBUDO-4-DASHBOARD PR #224 en 1ebcda1 (tree 209ecd8) APPROVED, ronda 2. CI verde en el SHA exacto (run 50544767081). F-1/F-2/F-3 de review-01 resueltos con pruebas que fallan sin el arreglo; AC-1..AC-6 verificados criterio por criterio; AC-7 queda para la verificacion humana en AWS DEV. Riesgo informativo: render en el limite de 20 consultas. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/review-02.json.
- 2026-12-19 (deployer, other-202612192210-deployer-supcaa743): DECISION: CRM-EMBUDO-4-DASHBOARD mergeado (PR #224, squash, release_sha 1773220, tree 209ecd8 == reviewed_tree). Publish run 50546414674 OK, scan HIGH/CRITICAL = 0 en ambas imagenes. Bundle domain-locked reproducible (sha256 acf8cbae...), S3 content-addressed + AV h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 (UNPROCESSED). LKG por observacion: h3-crm-calidad-5-refactor-datos-4e4b6a8-domainlocked-r1 (digests presentes en ECR). Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/deployment/merge-01.json y candidate-01.json.
- 2026-12-19 (reviewer, other-202612192228-reviewer-sup4fc542): DECISION: candidate de CRM-EMBUDO-4-DASHBOARD APPROVED (cause null). Arbol release 1773220 == reviewed 209ecd8, punta de origin/main; publish run 50546414674 success en el SHA; digests ACTIVE con scan HIGH/CRITICAL 0; bundle reconstruido independientemente con sha256 acf8cbae... identico; S3 ChecksumSHA256 y AV SourceBundle coinciden; LKG h3-crm-calidad-5-...-r1 observado Ready/Green/Ok con AV, bundle y digests presentes; plan version-only con rollback unico al LKG. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/candidate_review-01.json. Siguiente: Human Gate.

## Bloqueos
- Ninguno.
