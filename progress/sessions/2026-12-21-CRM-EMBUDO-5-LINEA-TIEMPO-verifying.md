# Sesion archivada: CRM-EMBUDO-5-LINEA-TIEMPO-verifying

- Archivada: 2026-12-21T03:19:50Z
- Estado: VERIFYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: VERIFYING (rol: deployer)
- Tarea: CRM-EMBUDO-5-LINEA-TIEMPO
- Proximo paso: Deployer: observabilidad + smoke; si hay criterios humanos esperar approve.py accept; verified o verify_failed
- Ultima transicion: deploy_succeeded (DEPLOYING -> VERIFYING)
- Actualizado: 2026-12-21T03:17:38Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-EMBUDO-5-LINEA-TIEMPO-deploying.md

## Estado reciente
- 2026-12-21: Tarea CRM-PROD-HARDENING-1 cerrada; resumen en tasks/completed/CRM-PROD-HARDENING-1.yaml
- 2026-12-21 (reviewer, other-202612210244-reviewer-sup53e0c0): DECISION: review APPROVED de CRM-EMBUDO-5-LINEA-TIEMPO en SHA 9609fb7 (tree 09445c1, PR #227). CI run 50715319055 success en el SHA exacto; AC-1..AC-5 verificados criterio por criterio en codigo y pruebas (14 pruebas nuevas verdes localmente, ui_css_audit sin empeorar, diff sin estilos en linea ni !important); AC-6 queda para aceptacion humana en DEV. Hallazgos: F-1 minor (etapa actual tras retroceso usa primera entrada), F-2..F-4 info. Evidencia: evidence/CRM-EMBUDO-5-LINEA-TIEMPO/reviewer/review-01.json.
- 2026-12-21 (deployer, other-202612210252-deployer-sup716133): DECISION: merge del PR #227 (squash, SHA revisado 9609fb7) -> release_sha e2f2714, arbol 09445c1 == reviewed_tree; evidencia merge-01.json. Preflight PASS (cuenta/region, environment Ready/Green/Ok con LKG h3-crm-prod-hardening-1-371e961-domainlocked-r1, AV del LKG y sus 2 digests ECR ACTIVE, checksum S3 del LKG coincide, Promote deshabilitado). Publish run 50717408563 success sobre e2f2714, scan sin hallazgos en ambas imagenes; bundle domain-locked sha256 a805ffc0 reproducible (2 construcciones identicas); S3 content-addressed (--if-none-match) + AV h3-crm-embudo-5-linea-tiempo-e2f2714-domainlocked-r1 UNPROCESSED. Evidencia: evidence/CRM-EMBUDO-5-LINEA-TIEMPO/deployment/candidate-01.json. Sin mutacion del runtime.
- 2026-12-21 (reviewer, other-202612210306-reviewer-sup2af794): DECISION: candidate_review APPROVED de CRM-EMBUDO-5-LINEA-TIEMPO (release e2f2714, tree 09445c1 == reviewed_tree, en origin/main). Publish run 50717408563 success en el SHA; digests app 417460d4 / caddy 29436d61 ACTIVE en repos IMMUTABLE, scan sin hallazgos; bundle reconstruido de forma independiente con sha256 a805ffc0 identico; S3 ChecksumSHA256 y SourceBundle de la AV coinciden; LKG h3-crm-prod-hardening-1-371e961-domainlocked-r1 observado Ready/Green/Ok, AV utilizable, checksum S3 y 2 digests ECR presentes. Plan version-only, rollback unico al LKG nombrado. Evidencia: evidence/CRM-EMBUDO-5-LINEA-TIEMPO/reviewer/candidate_review-01.json. Siguiente: Human Gate.
- 2026-12-21 (deployer, other-202612210312-deployer-sup55695a): DECISION: cutover version-only de CRM-EMBUDO-5-LINEA-TIEMPO ejecutado con 1 intento (update-environment a h3-crm-embudo-5-linea-tiempo-e2f2714-domainlocked-r1, aceptado 03:14:39Z, completado 03:15:17Z). Preflight PASS (cuenta/region, environment Ready/Green/Ok con LKG, AV candidata y del LKG UNPROCESSED, 4 digests ECR ACTIVE, Promote deshabilitado). Final: VersionLabel exacta, Ready/Green/Ok, eventos solo INFO; checksum S3 qAX/wJ4v... coincide. Sin option settings ni rollback. Evidencia: evidence/CRM-EMBUDO-5-LINEA-TIEMPO/deployment/deployment-01.json. Siguiente: deploy_succeeded; logs y smoke en VERIFYING.
- 2026-12-21 (deployer, other-202612210312-deployer-sup55695a): DECISION: deploy_succeeded aplicado (VERIFYING). Verificacion registrada (evidence/CRM-EMBUDO-5-LINEA-TIEMPO/deployment/verification-01.json, result PASS): environment Ready/Green/Ok con VersionLabel exacta, eventos solo INFO, checksum S3 coincide; smoke sin credenciales 7/7 PASS (leads 307 -> /login, dashboard 403 sin sesion, css 200, sin dominio legacy); conteos de logs desde 03:14:39Z: todos los patrones fuertes/debiles y Traceback = 0 (sin leer lineas). AC-5 met; AC-1..AC-4 (parte humana) y AC-6 pendientes de aceptacion humana.

## Paquete de verificacion humana (AC-6)
En AWS DEV (https://backoffice.dev.tupensioninteligente.cl, sesion propia) a 1366, 768 y 375 px, tema claro y oscuro: abrir un lead intermedio (Reunion agendada o En seguimiento), uno Cerrado y uno Perdido con motivo; confirmar el bloque "Recorrido del lead" dentro de la tarjeta de identidad, fechas y dias claros, etapa actual destacada, futuras tenues, variante roja en Perdido (leer el nodo Perdido al final del stepper, F-2), vertical limpio en movil con 0 px de desborde y armonia visual. Luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-6`.

## Bloqueos
- Ninguno.
