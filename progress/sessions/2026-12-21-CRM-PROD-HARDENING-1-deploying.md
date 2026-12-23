# Sesion archivada: CRM-PROD-HARDENING-1-deploying

- Archivada: 2026-12-21T00:45:14Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-PROD-HARDENING-1
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-21T00:39:42Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-crm-prod-hardening-1-candidate-review.md

## Estado reciente
- 2026-12-20 (reviewer, other-202612202335-reviewer-sup6a29c1): DECISION: REJECTED la revision de CRM-PROD-HARDENING-1 en bbf794e (tree 5fa09c4, PR #226, CI run 50694217938 verde). Hallazgos major: F-1 el submission_token no se libera ante excepciones de S3/BD (el reintento da 303 sin guardar la nota); F-2 la prueba de no-bloqueo usa TestClient sin context manager (un event loop por peticion), asi que pasa igual sin run_in_threadpool; F-3 quedan lecturas de BD sincronas en el event loop en las rutas de error y en el 409 de leads.py; F-4 un falso conflicto permanente con codigos de estado historicos (estado_anterior crudo frente a expected_state canonico); F-5 ninguna prueba de la ruta comprueba la publicacion SNS en BackgroundTasks solo con created. Minor F-6: el 409 del tablero no tiene prueba. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-01.json.
- 2026-12-20 (developer, other-202612202340-developer-sup59bf58): DECISION: rework de CRM-PROD-HARDENING-1 corrigiendo F-1..F-6 (liberar submission_token ante excepcion de S3/BD, portal compartido en la prueba de no-bloqueo, run_in_threadpool en rutas de error y 409, normalizar estados historicos en _ensure_expected_state_matches, pruebas de ruta de BackgroundTasks y 409 del tablero). SHA 1a59399a1a67, PR #226, CI verde. Evidencia: evidence/CRM-PROD-HARDENING-1/developer/developer-02.json.
- 2026-12-21 (reviewer, other-202612210008-reviewer-sup315b50): DECISION: APPROVED la revision de CRM-PROD-HARDENING-1 en 1a59399 (tree a773695, PR #226, CI run 50697843537 verde). F-1..F-6 corregidos y verificados en el diff y con pruebas (109 passed localmente). Solo hallazgos info: F-7 statement_timeout 10 s global, F-8 publicador lento no medido, F-9 deduplicador por proceso. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-02.json.
- 2026-12-21 (deployer, other-202612210011-deployer-supc27a01): DECISION: merge del PR #226 (squash, match-head 1a59399) -> release_sha 371e961 (tree a773695 == reviewed_tree); evidencia deployment/merge-01.json. Publish run 50699390065 (success, scan 0 HIGH/CRITICAL), bundle domain-locked sha256 f689f176... reproducible (2 builds identicos), S3 key content-addressed + AV h3-crm-prod-hardening-1-371e961-domainlocked-r1 (UNPROCESSED). LKG observado: h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (digests ECR presentes, bundle S3 intacto). Candidate: evidence/CRM-PROD-HARDENING-1/deployment/candidate-01.json. Nota: el archivo .harness-release/merge-payload.json (residuo no versionado de una tarea previa) fue sobrescrito con el payload de esta tarea.
- 2026-12-21 (reviewer, other-202612210025-reviewer-supa3d3e6): DECISION: candidate APPROVED (cause null) para release 371e961 / AV h3-crm-prod-hardening-1-371e961-domainlocked-r1. Verificado de forma independiente: tree de release == tree revisado (a773695), release en origin/main, publish run 50699390065 success en el SHA, digests ACTIVE con scan sin hallazgos, bundle reconstruido con sha256 f689f176... identico, checksum S3 y SourceBundle de la AV coinciden, LKG h3-crm-embudo-4-ajustes-26184e9 observado Ready/Green/Ok con digests en ECR y bundle S3 intacto, plan version-only con rollback unico condicionado. Solo hallazgos info (CR-1..CR-3). Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/candidate_review-01.json.
- 2026-12-21 (deployer, other-202612210040-deployer-supcdec34): DECISION: cutover version-only de CRM-PROD-HARDENING-1 a AV h3-crm-prod-hardening-1-371e961-domainlocked-r1 (release 371e961). Preflight PASS (cuenta/region, environment Ready/Green/Ok con LKG, AV y 4 digests ECR ACTIVE, Promote deshabilitado). Un unico update-environment aceptado a las 00:42:31Z; completado 00:43:05Z; Ready/Green/Ok con VersionLabel exacta; cadena de identidad verificada (AV SourceBundle y checksum S3 coinciden). Sin rollback. Evidencia: evidence/CRM-PROD-HARDENING-1/deployment/deployment-01.json. Pendiente en VERIFYING: smoke, conteos de logs y AC-7 humano; vigilar timeouts de consulta (F-7).

## Bloqueos
- Ninguno.
