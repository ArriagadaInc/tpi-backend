# Sesion archivada: CRM-PROD-HARDENING-1-verifying

- Archivada: 2026-12-21T00:47:49Z
- Estado: VERIFYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: VERIFYING (rol: deployer)
- Tarea: CRM-PROD-HARDENING-1
- Proximo paso: Deployer: observabilidad + smoke; si hay criterios humanos esperar approve.py accept; verified o verify_failed
- Ultima transicion: deploy_succeeded (DEPLOYING -> VERIFYING)
- Actualizado: 2026-12-21T00:45:19Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-PROD-HARDENING-1-deploying.md

## Estado reciente
- 2026-12-20 (developer, other-202612202340-developer-sup59bf58): DECISION: rework de CRM-PROD-HARDENING-1 corrigiendo F-1..F-6 (liberar submission_token ante excepcion de S3/BD, portal compartido en la prueba de no-bloqueo, run_in_threadpool en rutas de error y 409, normalizar estados historicos en _ensure_expected_state_matches, pruebas de ruta de BackgroundTasks y 409 del tablero). SHA 1a59399a1a67, PR #226, CI verde. Evidencia: evidence/CRM-PROD-HARDENING-1/developer/developer-02.json.
- 2026-12-21 (reviewer, other-202612210008-reviewer-sup315b50): DECISION: APPROVED la revision de CRM-PROD-HARDENING-1 en 1a59399 (tree a773695, PR #226, CI run 50697843537 verde). F-1..F-6 corregidos y verificados en el diff y con pruebas (109 passed localmente). Solo hallazgos info: F-7 statement_timeout 10 s global, F-8 publicador lento no medido, F-9 deduplicador por proceso. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-02.json.
- 2026-12-21 (deployer, other-202612210011-deployer-supc27a01): DECISION: merge del PR #226 (squash, match-head 1a59399) -> release_sha 371e961 (tree a773695 == reviewed_tree); evidencia deployment/merge-01.json. Publish run 50699390065 (success, scan 0 HIGH/CRITICAL), bundle domain-locked sha256 f689f176... reproducible (2 builds identicos), S3 key content-addressed + AV h3-crm-prod-hardening-1-371e961-domainlocked-r1 (UNPROCESSED). LKG observado: h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (digests ECR presentes, bundle S3 intacto). Candidate: evidence/CRM-PROD-HARDENING-1/deployment/candidate-01.json. Nota: el archivo .harness-release/merge-payload.json (residuo no versionado de una tarea previa) fue sobrescrito con el payload de esta tarea.
- 2026-12-21 (reviewer, other-202612210025-reviewer-supa3d3e6): DECISION: candidate APPROVED (cause null) para release 371e961 / AV h3-crm-prod-hardening-1-371e961-domainlocked-r1. Verificado de forma independiente: tree de release == tree revisado (a773695), release en origin/main, publish run 50699390065 success en el SHA, digests ACTIVE con scan sin hallazgos, bundle reconstruido con sha256 f689f176... identico, checksum S3 y SourceBundle de la AV coinciden, LKG h3-crm-embudo-4-ajustes-26184e9 observado Ready/Green/Ok con digests en ECR y bundle S3 intacto, plan version-only con rollback unico condicionado. Solo hallazgos info (CR-1..CR-3). Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/candidate_review-01.json.
- 2026-12-21 (deployer, other-202612210040-deployer-supcdec34): DECISION: cutover version-only de CRM-PROD-HARDENING-1 a AV h3-crm-prod-hardening-1-371e961-domainlocked-r1 (release 371e961). Preflight PASS (cuenta/region, environment Ready/Green/Ok con LKG, AV y 4 digests ECR ACTIVE, Promote deshabilitado). Un unico update-environment aceptado a las 00:42:31Z; completado 00:43:05Z; Ready/Green/Ok con VersionLabel exacta; cadena de identidad verificada (AV SourceBundle y checksum S3 coinciden). Sin rollback. Evidencia: evidence/CRM-PROD-HARDENING-1/deployment/deployment-01.json. Pendiente en VERIFYING: smoke, conteos de logs y AC-7 humano; vigilar timeouts de consulta (F-7).
- 2026-12-21 (deployer, other-202612210040-deployer-supcdec34): DECISION: VERIFYING de CRM-PROD-HARDENING-1 PASS. Environment Ready/Green/Ok con VersionLabel exacta; smoke sin credenciales PASS (public 200, login 200, catalogs 200, /leads 307 -> /login, /dashboard 403 sin sesion, css 200, sin referencias a dominio legacy); conteos de logs desde el cutover: 0 en todos los patrones y 0 Traceback (sin leer lineas). Evidencia: evidence/CRM-PROD-HARDENING-1/deployment/verification-01.json. NO se ejecuta `verified` hasta que exista aceptacion humana.

## Paquete de verificacion para el humano (AC pendientes)
Ejecutar en AWS DEV con sesion autenticada y luego: `python scripts/harness/approve.py accept --decision accept --criteria AC-3,AC-4,AC-5,AC-7`
- AC-5 / AC-7(a): el pill "Ambiente DEV" se ve correctamente en el backoffice DEV.
- AC-3 / AC-7(b): en un lead de prueba, el formulario de nota envia submission_token y un doble envio no duplica comentarios ni adjuntos.
- AC-4 / AC-7(c): un expected_state obsoleto responde 409 con aviso amable, sin pisar el estado real ni 500.
- AC-7(d): diagnostico de concurrencia en DEV con 0 errores 5xx y 0 Traceback en CloudWatch.
- Vigilar (F-7): errores de timeout de consulta (statement_timeout 10 s) en exportaciones XLSX y dashboard.
- Residuos posibles: comentarios o cambios de estado en leads de prueba generados por la propia verificacion.
- Siguiente paso del Deployer tras `accept`: `transition.py verified --evidence evidence/CRM-PROD-HARDENING-1/deployment/verification-01.json`.

## Bloqueos
- Ninguno.
