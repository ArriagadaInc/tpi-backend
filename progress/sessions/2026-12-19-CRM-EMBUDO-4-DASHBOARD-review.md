# Sesion archivada: CRM-EMBUDO-4-DASHBOARD-review

- Archivada: 2026-12-19T21:49:29Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-EMBUDO-4-DASHBOARD
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-19T21:46:01Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-19-CRM-EMBUDO-4-DASHBOARD-developer.md

## Estado reciente
- 2026-12-19 (deployer, other-202612191902-deployer-supbda679): DECISION: Human Gate aprobado para 4e4b6a8; preflight corto PASS (cuenta 821656895812, us-east-2, environment Ready/Green/Ok en el LKG, AV candidata UNPROCESSED con SourceBundle y checksum S3 esperados, digests del candidate y del LKG ACTIVE en ECR). Un unico `update-environment` version-only aceptado 19:05:32Z; convergencia en ~38 s con VersionLabel `h3-crm-calidad-5-refactor-datos-4e4b6a8-domainlocked-r1` y Ready/Green/Ok; eventos solo INFO; cadena de identidad verificada. Sin rollback. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/deployment-01.json. Siguiente: deploy_succeeded; luego VERIFYING (smoke, conteos de logs, AC-5 humano).
- 2026-12-19 (deployer, other-202612191902-deployer-supbda679): `deploy_succeeded` aplicado; estado VERIFYING. Verificacion automatizada PASS: environment Ready/Green/Ok con la VersionLabel aprobada, eventos solo INFO, smoke sin credenciales 6/6 PASS (public 200, login 200, catalogs 200, /leads 307 -> /login, css 200, sin dominios legacy), conteos de logs desde 19:05:32Z todos 0 (fuertes, debiles y Traceback). Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/verification-01.json (AC-1..AC-4 met; AC-5 pending_human).
- DECISION: no se aplica `verified` todavia: la tarea exige aceptacion humana (AC-5). Criterio humano pendiente para el humano en AWS DEV (con sesion): AC-5 = asignar un lead a un asesor y ver que aparece en su cartera y en el historial; tablero con busqueda, filtros, orden y paginacion igual que antes; dashboard ejecutivo con los filtros de siempre para un Socio y para un Coordinador. Comando del humano: `python scripts/harness/approve.py accept --decision accept --criteria AC-5`. Luego el Deployer aplica `verified` (otra invocacion).
- 2026-12-19 (deployer, other-202612192023-deployer-sup5c22cd): DECISION: el humano acepto AC-5 (acceptance-01, 20:22:29Z: Socio asignacion/cartera/historial, filtros/orden/paginacion y dashboard OK; Coordinador /leads OK y /dashboard 403 fail-closed segun RBAC H3.3.4). Re-observado el environment: VersionLabel aprobada, DateUpdated sin cambios, Ready/Green/Ok. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/verification-02.json (AC-1..AC-5 met). Se aplica `verified` -> DONE. Pendiente de backlog: hallazgo F-1 (assign_lead hace commit tambien al devolver False; restaurar rollback).
- 2026-12-19: Tarea CRM-CALIDAD-5-REFACTOR-DATOS cerrada; resumen en tasks/completed/CRM-CALIDAD-5-REFACTOR-DATOS.yaml
- 2026-12-19 (reviewer, other-202612192145-reviewer-supdff5fd): DECISION: CRM-EMBUDO-4-DASHBOARD PR #224 en 78a83bb (tree 3aa0914) REJECTED, ronda 1. CI verde en el SHA exacto. Hallazgo major F-1: el embudo cuenta leads que visitaron exactamente cada estado, no los que alcanzaron la etapa o una posterior; con los saltos permitidos (asignado -> reunion_agendada, Socio a cualquier destino) la tasa paso a paso puede superar 100 % y la acumulada no es monotona; faltan pruebas de salto. Minor F-2 (estado vacio de Motivos inalcanzable: siempre 6 filas 0/0) y F-3 (prueba de doble codigo legacy+canonico en el mismo lead). Evidencia: evidence/CRM-EMBUDO-4-DASHBOARD/reviewer/review-01.json.

## Bloqueos
- Ninguno.
