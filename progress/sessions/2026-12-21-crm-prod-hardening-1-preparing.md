# Sesion archivada: crm-prod-hardening-1-preparing

- Archivada: 2026-12-21T00:25:14Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-PROD-HARDENING-1
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: merged_deploy (MERGING -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-21T00:12:28Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-PROD-HARDENING-1-review.md

## Estado reciente
- 2026-12-20 (deployer, other-202612201832-deployer-supf4e0a3): DECISION: cold start en VERIFYING. Contrastado con filesystem/Git/evidencia: acceptance-01.json (approve.py, interactivo, decision accepted, 2026-12-20T18:32:13Z) cubre AC-1, AC-2, AC-3, AC-4, AC-5 y AC-7; AC-6 (automated) esta `met` en verification-01.json (PASS); origin/main == release_sha 26184e9. Se cumple la guard `verification_passed`; se aplica `verified` (DONE cierra la tarea).
- 2026-12-20: Tarea CRM-EMBUDO-4-AJUSTES cerrada; resumen en tasks/completed/CRM-EMBUDO-4-AJUSTES.yaml
- 2026-12-20 (reviewer, other-202612202335-reviewer-sup6a29c1): DECISION: REJECTED la revision de CRM-PROD-HARDENING-1 en bbf794e (tree 5fa09c4, PR #226, CI run 50694217938 verde). Hallazgos major: F-1 el submission_token no se libera ante excepciones de S3/BD (el reintento da 303 sin guardar la nota); F-2 la prueba de no-bloqueo usa TestClient sin context manager (un event loop por peticion), asi que pasa igual sin run_in_threadpool; F-3 quedan lecturas de BD sincronas en el event loop en las rutas de error y en el 409 de leads.py; F-4 un falso conflicto permanente con codigos de estado historicos (estado_anterior crudo frente a expected_state canonico); F-5 ninguna prueba de la ruta comprueba la publicacion SNS en BackgroundTasks solo con created. Minor F-6: el 409 del tablero no tiene prueba. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-01.json.
- 2026-12-20 (developer, other-202612202340-developer-sup59bf58): DECISION: rework de CRM-PROD-HARDENING-1 corrigiendo F-1..F-6 (liberar submission_token ante excepcion de S3/BD, portal compartido en la prueba de no-bloqueo, run_in_threadpool en rutas de error y 409, normalizar estados historicos en _ensure_expected_state_matches, pruebas de ruta de BackgroundTasks y 409 del tablero). SHA 1a59399a1a67, PR #226, CI verde. Evidencia: evidence/CRM-PROD-HARDENING-1/developer/developer-02.json.
- 2026-12-21 (reviewer, other-202612210008-reviewer-sup315b50): DECISION: APPROVED la revision de CRM-PROD-HARDENING-1 en 1a59399 (tree a773695, PR #226, CI run 50697843537 verde). F-1..F-6 corregidos y verificados en el diff y con pruebas (109 passed localmente). Solo hallazgos info: F-7 statement_timeout 10 s global, F-8 publicador lento no medido, F-9 deduplicador por proceso. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-02.json.
- 2026-12-21 (deployer, other-202612210011-deployer-supc27a01): DECISION: merge del PR #226 (squash, match-head 1a59399) -> release_sha 371e961 (tree a773695 == reviewed_tree); evidencia deployment/merge-01.json. Publish run 50699390065 (success, scan 0 HIGH/CRITICAL), bundle domain-locked sha256 f689f176... reproducible (2 builds identicos), S3 key content-addressed + AV h3-crm-prod-hardening-1-371e961-domainlocked-r1 (UNPROCESSED). LKG observado: h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (digests ECR presentes, bundle S3 intacto). Candidate: evidence/CRM-PROD-HARDENING-1/deployment/candidate-01.json. Nota: el archivo .harness-release/merge-payload.json (residuo no versionado de una tarea previa) fue sobrescrito con el payload de esta tarea.

## Bloqueos
- Ninguno.
