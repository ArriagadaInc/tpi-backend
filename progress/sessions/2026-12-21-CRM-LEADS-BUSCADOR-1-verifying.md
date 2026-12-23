# Sesion archivada: CRM-LEADS-BUSCADOR-1-verifying

- Archivada: 2026-12-21T13:45:04Z
- Estado: VERIFYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: VERIFYING (rol: deployer)
- Tarea: CRM-LEADS-BUSCADOR-1
- Proximo paso: Deployer: observabilidad + smoke; si hay criterios humanos esperar approve.py accept; verified o verify_failed
- Ultima transicion: deploy_succeeded (DEPLOYING -> VERIFYING)
- Actualizado: 2026-12-21T13:42:30Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-LEADS-BUSCADOR-1-deploying.md

## Estado reciente
- 2026-12-21 (reviewer, other-202612211302-reviewer-supde2f83): DECISION: review APPROVED de CRM-LEADS-BUSCADOR-1 (SHA 12bd4d0, tree 36cab31, PR #228, CI run 50804351250 success en el SHA; 3102 passed, cobertura 91.78%; las 5 pruebas de integracion del buscador PASSED contra PostgreSQL). F-1..F-4 resueltos. Minor no bloqueantes: F-6 (comprobacion negativa de comodines debil), F-7 (ruido por telefono sin prefijo; limpieza tardia en prueba de Edad). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/reviewer/review-02.json. Siguiente: merge (Deployer).
- 2026-12-21 (deployer, other-202612211305-deployer-sup99d82a): DECISION: merge del PR #228 completado (squash, release_sha 644cf6cef951d03d3701e3541bf6a5bd9a5f51a3, tree 36cab31 == reviewed_tree, padre e2f2714). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/merge-01.json; transicion `merged` aplicada (-> PREPARING_DEPLOYMENT). El primer preflight AWS (`sts get-caller-identity`) fallo por sesion AWS expirada; no se ejecuto ninguna otra operacion AWS.
- 2026-12-21 (deployer, other-202612211312-deployer-supfd9c91): DECISION: candidate listo para CRM-LEADS-BUSCADOR-1 (release_sha 644cf6c). Sesion AWS reautenticada; preflight PASS (cuenta 821656895812, us-east-2, environment Ready/Green/Ok con LKG observado h3-crm-embudo-5-linea-tiempo-e2f2714-domainlocked-r1, digests del LKG presentes en ECR, bundle del LKG intacto en S3, Promote deshabilitado). Publish run 50808604362 success, scan HIGH/CRITICAL = 0; bundle domain-locked reproducible (sha256 f8df28d8...), S3 content-addressed y AV h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 (UNPROCESSED). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/candidate-01.json. Siguiente: candidate_ready (revision del Reviewer).
- 2026-12-21 (reviewer, other-202612211327-reviewer-sup6c7696): DECISION: candidate_review APPROVED de CRM-LEADS-BUSCADOR-1 (release_sha 644cf6c, tree 36cab31 == reviewed_tree, en origin/main). 23/23 checks PASS: publish run 50808604362 success en el SHA; digests app 9198edf3/caddy d6a92818 ACTIVE en repos IMMUTABLE, scan HIGH/CRITICAL = 0; bundle reconstruido independiente sha256 f8df28d8 identico; S3 ChecksumSHA256 y AV SourceBundle coinciden; LKG h3-crm-embudo-5-linea-tiempo-e2f2714-domainlocked-r1 observado Ready/Green/Ok, AV usable y digests presentes; plan version-only con rollback unico al LKG. Hallazgos solo info (AV UNPROCESSED; AC-5 pendiente de aceptacion humana). Evidencia: evidence/CRM-LEADS-BUSCADOR-1/reviewer/candidate_review-01.json. Siguiente: Human Gate.
- 2026-12-21 (deployer, other-202612211337-deployer-sup0fce10): DECISION: cutover de CRM-LEADS-BUSCADOR-1 completado (release_sha 644cf6c). Preflight corto PASS (cuenta 821656895812, environment Ready/Green/Ok sobre el LKG, AV candidata y digests app/caddy ACTIVE, ChecksumSHA256 del bundle coincide). Un unico update-environment version-only aceptado a las 13:38:34Z; update completado a las 13:39:09Z; Ready/Green/Ok con VersionLabel h3-crm-leads-buscador-1-644cf6c-domainlocked-r1 reconfirmado ~13:42Z; eventos solo INFO. Sin option settings, sin rollback. Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/deployment-01.json. Siguiente: deploy_succeeded; luego VERIFYING (smoke, conteos de logs; AC-5 humano).
- 2026-12-21 (deployer, other-202612211337-deployer-sup0fce10): DECISION: `deploy_succeeded` aplicado (-> VERIFYING). Verificacion tecnica PASS: environment Ready/Green/Ok con VersionLabel h3-crm-leads-buscador-1-644cf6c-domainlocked-r1; cadena de identidad VersionLabel -> AV SourceBundle -> ChecksumSHA256 -> digests coherente; smoke sin credenciales 7/7 PASS (200 en publico/login/catalogs/css, /leads 307 a /login, /dashboard 403 sin sesion, sin referencias a dominios legacy); conteos de logs desde 13:38:34Z: 8 indicadores y Traceback en 0. Sin escrituras AWS en VERIFYING. Evidencia: evidence/CRM-LEADS-BUSCADOR-1/deployment/verification-01.json.
- PAQUETE DE VERIFICACION HUMANA (pendiente): el humano debe comprobar en AWS DEV con sesion, sobre los 10.100+ leads: (a) buscar "50.002" y "50002" devuelve solo leads cuyo RUT parte por 50002; (b) buscar "14" no devuelve leads ajenos; (c) "Maria Rojas" y "Perez" encuentran "María" y "Pérez", y la multi-palabra funciona en cualquier orden; (d) orden por Edad (Descendente = mayores primero, Ascendente = menores primero) y por RUT (orden numerico) sin 5xx, sin Traceback y en menos de 2 s; ademas etiqueta "Buscar por nombre o RUT" y filtros AFP/Estado/Fechas intactos. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-5`. Despues el Deployer aplica `verified`.

## Bloqueos
- Ninguno.
