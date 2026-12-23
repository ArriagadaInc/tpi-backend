# Sesion archivada: CRM-EMBUDO-4-DASHBOARD-developer

- Archivada: 2026-12-19T22:06:53Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-4-DASHBOARD
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: resume_development (REVIEW_REJECTED -> DEVELOPING)
- Actualizado: 2026-12-19T21:50:31Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-19-CRM-EMBUDO-4-DASHBOARD-review.md

## Estado reciente
- 2026-12-19 (deployer, other-202612191902-deployer-supbda679): `deploy_succeeded` aplicado; estado VERIFYING. Verificacion automatizada PASS: environment Ready/Green/Ok con la VersionLabel aprobada, eventos solo INFO, smoke sin credenciales 6/6 PASS (public 200, login 200, catalogs 200, /leads 307 -> /login, css 200, sin dominios legacy), conteos de logs desde 19:05:32Z todos 0 (fuertes, debiles y Traceback). Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/verification-01.json (AC-1..AC-4 met; AC-5 pending_human).
- DECISION: no se aplica `verified` todavia: la tarea exige aceptacion humana (AC-5). Criterio humano pendiente para el humano en AWS DEV (con sesion): AC-5 = asignar un lead a un asesor y ver que aparece en su cartera y en el historial; tablero con busqueda, filtros, orden y paginacion igual que antes; dashboard ejecutivo con los filtros de siempre para un Socio y para un Coordinador. Comando del humano: `python scripts/harness/approve.py accept --decision accept --criteria AC-5`. Luego el Deployer aplica `verified` (otra invocacion).
- 2026-12-19 (deployer, other-202612192023-deployer-sup5c22cd): DECISION: el humano acepto AC-5 (acceptance-01, 20:22:29Z: Socio asignacion/cartera/historial, filtros/orden/paginacion y dashboard OK; Coordinador /leads OK y /dashboard 403 fail-closed segun RBAC H3.3.4). Re-observado el environment: VersionLabel aprobada, DateUpdated sin cambios, Ready/Green/Ok. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/verification-02.json (AC-1..AC-5 met). Se aplica `verified` -> DONE. Pendiente de backlog: hallazgo F-1 (assign_lead hace commit tambien al devolver False; restaurar rollback).
- 2026-12-19: Tarea CRM-CALIDAD-5-REFACTOR-DATOS cerrada; resumen en tasks/completed/CRM-CALIDAD-5-REFACTOR-DATOS.yaml
- 2026-12-19 (reviewer, other-202612192145-reviewer-supdff5fd): DECISION: CRM-EMBUDO-4-DASHBOARD PR #224 en 78a83bb (tree 3aa0914) REJECTED, ronda 1. CI verde en el SHA exacto. Hallazgo major F-1: el embudo cuenta leads que visitaron exactamente cada estado, no los que alcanzaron la etapa o una posterior; con los saltos permitidos (asignado -> reunion_agendada, Socio a cualquier destino) la tasa paso a paso puede superar 100 % y la acumulada no es monotona; faltan pruebas de salto. Minor F-2 (estado vacio de Motivos inalcanzable: siempre 6 filas 0/0) y F-3 (prueba de doble codigo legacy+canonico en el mismo lead). Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/review-01.json.
- 2026-12-19 (developer, other-202612192149-developer-sup99acdb): retrabajo R1 de CRM-EMBUDO-4-DASHBOARD. DECISION: F-1 corregido contando por etapa los leads cuya etapa progresiva maxima alcanzada es esa o una posterior (n no creciente, step_rate <= 100 %, acumulada monotona); F-2 devuelve [] sin perdidos (estado vacio); F-3 cubre doble codigo legacy+canonico en el mismo lead. Tests nuevos: test_build_funnel_stages_skipped_stage_is_monotonic, test_motivos_perdida_empty_when_no_lost_leads. ruff/black/mypy verdes; CI verde en 1ebcda1. Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/developer/developer-02.json.

## Bloqueos
- Ninguno.
