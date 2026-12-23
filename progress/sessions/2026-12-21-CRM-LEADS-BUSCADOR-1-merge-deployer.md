# Sesion archivada: CRM-LEADS-BUSCADOR-1-merge-deployer

- Archivada: 2026-12-21T13:07:10Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-LEADS-BUSCADOR-1
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: merged_deploy (MERGING -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-21T13:06:50Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-LEADS-BUSCADOR-1-reviewer-2.md

## Estado reciente
- 2026-12-21 (deployer, other-202612210327-deployer-supb0f07a): DECISION: aceptacion humana registrada (approvals/acceptance-01.json, decision accepted, AC-1..AC-4 y AC-6 accepted; AC-5 met por verificacion automatizada). Verificacion PASS vigente (verification-01.json): VersionLabel exacta, Ready/Green/Ok, smoke 7/7, conteos de logs en 0. Se aplica `verified` (-> DONE) con esa evidencia. Sin acciones AWS en esta sesion.
- 2026-12-21: Tarea CRM-EMBUDO-5-LINEA-TIEMPO cerrada; resumen en tasks/completed/CRM-EMBUDO-5-LINEA-TIEMPO.yaml
- 2026-12-21 (reviewer, other-202612211223-reviewer-sup0bb64a): DECISION: review REJECTED de CRM-LEADS-BUSCADOR-1 (SHA 087025b, tree 9c29a12, PR #228, CI run 50798187070 success en el SHA). AC-1/2/3 con codigo correcto; AC-4 FAIL: F-1 major (no hay pruebas de integracion contra PostgreSQL para tildes, prefijo RUT sin ruido, orden RUT numerico y Edad NULLS LAST), F-2 major (sin pruebas de sort_by=edad en paginacion/tablero/export). Minor: F-3 translate solo mayusculas acentuadas (depende del ctype de la BD), F-4 test_h3_3_6_export_full intermitente si el sufijo hex es solo digitos. Evidencia: evidence/CRM-LEADS-BUSCADOR-1/reviewer/review-01.json. Siguiente: rework del Developer (ronda 1/3).
- 2026-12-21 (developer, other-202612211228-developer-sup79aa06): DECISION: rework ronda 1 cerrado (commit 12bd4d0, PR #228). F-1: pruebas de integracion contra PostgreSQL en tests/integration/test_crm_buscador_ordenamiento.py; F-2: pruebas de rutas web en tests/unit/test_crm_buscador_web.py; F-3: mapeo de tildes con mayusculas y minusculas acentuadas; F-4: sufijo alfabetico fijo en test_h3_3_6_export_full.py. CI verde en el SHA (6/6 jobs). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/developer/developer-02.json. Siguiente: submit_for_review.
- 2026-12-21 (reviewer, other-202612211302-reviewer-supde2f83): DECISION: review APPROVED de CRM-LEADS-BUSCADOR-1 (SHA 12bd4d0, tree 36cab31, PR #228, CI run 50804351250 success en el SHA; 3102 passed, cobertura 91.78%; las 5 pruebas de integracion del buscador PASSED contra PostgreSQL). F-1..F-4 resueltos. Minor no bloqueantes: F-6 (comprobacion negativa de comodines debil), F-7 (ruido por telefono sin prefijo; limpieza tardia en prueba de Edad). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/reviewer/review-02.json. Siguiente: merge (Deployer).

- 2026-12-21 (deployer, other-202612211305-deployer-sup99d82a): DECISION: merge del PR #228 completado (squash, release_sha 644cf6cef951d03d3701e3541bf6a5bd9a5f51a3, tree 36cab31 == reviewed_tree, padre e2f2714). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/merge-01.json; transicion `merged` aplicada (-> PREPARING_DEPLOYMENT). El primer preflight AWS (`sts get-caller-identity`) fallo por sesion AWS expirada; no se ejecuto ninguna otra operacion AWS.

## Bloqueos
- BLOCKER: sesion AWS del perfil `tpi-dev` expirada ("Your session has expired. Please reauthenticate using 'aws login'"). El humano debe reautenticar el perfil `tpi-dev` en su terminal y reanudar el Deployer en PREPARING_DEPLOYMENT (preflight -> publish ECR del release SHA 644cf6c -> bundle -> staging -> candidate).
