# Sesion archivada: CRM-LEADS-BUSCADOR-1-candidate-review

- Archivada: 2026-12-21T13:31:36Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-LEADS-BUSCADOR-1
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-21T13:27:35Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-LEADS-BUSCADOR-1-preparing-deployment.md

## Estado reciente
- 2026-12-21 (reviewer, other-202612211223-reviewer-sup0bb64a): DECISION: review REJECTED de CRM-LEADS-BUSCADOR-1 (SHA 087025b, tree 9c29a12, PR #228, CI run 50798187070 success en el SHA). AC-1/2/3 con codigo correcto; AC-4 FAIL: F-1 major (no hay pruebas de integracion contra PostgreSQL para tildes, prefijo RUT sin ruido, orden RUT numerico y Edad NULLS LAST), F-2 major (sin pruebas de sort_by=edad en paginacion/tablero/export). Minor: F-3 translate solo mayusculas acentuadas (depende del ctype de la BD), F-4 test_h3_3_6_export_full intermitente si el sufijo hex es solo digitos. Evidencia: evidence/CRM-LEADS-BUSCADOR-1/reviewer/review-01.json. Siguiente: rework del Developer (ronda 1/3).
- 2026-12-21 (developer, other-202612211228-developer-sup79aa06): DECISION: rework ronda 1 cerrado (commit 12bd4d0, PR #228). F-1: pruebas de integracion contra PostgreSQL en tests/integration/test_crm_buscador_ordenamiento.py; F-2: pruebas de rutas web en tests/unit/test_crm_buscador_web.py; F-3: mapeo de tildes con mayusculas y minusculas acentuadas; F-4: sufijo alfabetico fijo en test_h3_3_6_export_full.py. CI verde en el SHA (6/6 jobs). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/developer/developer-02.json. Siguiente: submit_for_review.
- 2026-12-21 (reviewer, other-202612211302-reviewer-supde2f83): DECISION: review APPROVED de CRM-LEADS-BUSCADOR-1 (SHA 12bd4d0, tree 36cab31, PR #228, CI run 50804351250 success en el SHA; 3102 passed, cobertura 91.78%; las 5 pruebas de integracion del buscador PASSED contra PostgreSQL). F-1..F-4 resueltos. Minor no bloqueantes: F-6 (comprobacion negativa de comodines debil), F-7 (ruido por telefono sin prefijo; limpieza tardia en prueba de Edad). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/reviewer/review-02.json. Siguiente: merge (Deployer).
- 2026-12-21 (deployer, other-202612211305-deployer-sup99d82a): DECISION: merge del PR #228 completado (squash, release_sha 644cf6cef951d03d3701e3541bf6a5bd9a5f51a3, tree 36cab31 == reviewed_tree, padre e2f2714). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/merge-01.json; transicion `merged` aplicada (-> PREPARING_DEPLOYMENT). El primer preflight AWS (`sts get-caller-identity`) fallo por sesion AWS expirada; no se ejecuto ninguna otra operacion AWS.
- 2026-12-21 (deployer, other-202612211312-deployer-supfd9c91): DECISION: candidate listo para CRM-LEADS-BUSCADOR-1 (release_sha 644cf6c). Sesion AWS reautenticada; preflight PASS (cuenta 821656895812, us-east-2, environment Ready/Green/Ok con LKG observado h3-crm-embudo-5-linea-tiempo-e2f2714-domainlocked-r1, digests del LKG presentes en ECR, bundle del LKG intacto en S3, Promote deshabilitado). Publish run 50808604362 success, scan HIGH/CRITICAL = 0; bundle domain-locked reproducible (sha256 f8df28d8...), S3 content-addressed y AV h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 (UNPROCESSED). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/candidate-01.json. Siguiente: candidate_ready (revision del Reviewer).
- 2026-12-21 (reviewer, other-202612211327-reviewer-sup6c7696): DECISION: candidate_review APPROVED de CRM-LEADS-BUSCADOR-1 (release_sha 644cf6c, tree 36cab31 == reviewed_tree, en origin/main). 23/23 checks PASS: publish run 50808604362 success en el SHA; digests app 9198edf3/caddy d6a92818 ACTIVE en repos IMMUTABLE, scan HIGH/CRITICAL = 0; bundle reconstruido independiente sha256 f8df28d8 identico; S3 ChecksumSHA256 y AV SourceBundle coinciden; LKG h3-crm-embudo-5-linea-tiempo-e2f2714-domainlocked-r1 observado Ready/Green/Ok, AV usable y digests presentes; plan version-only con rollback unico al LKG. Hallazgos solo info (AV UNPROCESSED; AC-5 pendiente de aceptacion humana). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/reviewer/candidate_review-01.json. Siguiente: Human Gate.

## Bloqueos
- Ninguno.
