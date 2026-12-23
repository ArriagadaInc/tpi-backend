# Sesion archivada: CRM-PROD-HARDENING-1-review

- Archivada: 2026-12-21T00:11:00Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-PROD-HARDENING-1
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-21T00:09:02Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-21-CRM-PROD-HARDENING-1-developer.md

## Estado reciente
- 2026-12-20 (deployer, other-202612201751-deployer-supdbc18b): DECISION: cold start en VERIFYING contrastado con filesystem/Git: verification-01.json existe (PASS), origin/main == release_sha 26184e9 y no hay evidencia `acceptance`. Se cumple la guard `verification_passed` salvo la aceptacion humana (AC-1..AC-5 y AC-7 pendientes), asi que NO se aplica `verified`. El humano debe ejecutar en su terminal: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5,AC-7` tras la comprobacion visual en AWS DEV (Socio, 1366/768/375 px, claro/oscuro; confirmar F-3: granularidad sola no abre el desplegable). Luego el Deployer aplica `verified`.
- 2026-12-20 (deployer, other-202612201832-deployer-supf4e0a3): DECISION: cold start en VERIFYING. Contrastado con filesystem/Git/evidencia: acceptance-01.json (approve.py, interactivo, decision accepted, 2026-12-20T18:32:13Z) cubre AC-1, AC-2, AC-3, AC-4, AC-5 y AC-7; AC-6 (automated) esta `met` en verification-01.json (PASS); origin/main == release_sha 26184e9. Se cumple la guard `verification_passed`; se aplica `verified` (DONE cierra la tarea).
- 2026-12-20: Tarea CRM-EMBUDO-4-AJUSTES cerrada; resumen en tasks/completed/CRM-EMBUDO-4-AJUSTES.yaml
- 2026-12-20 (reviewer, other-202612202335-reviewer-sup6a29c1): DECISION: REJECTED la revision de CRM-PROD-HARDENING-1 en bbf794e (tree 5fa09c4, PR #226, CI run 50694217938 verde). Hallazgos major: F-1 el submission_token no se libera ante excepciones de S3/BD (el reintento da 303 sin guardar la nota); F-2 la prueba de no-bloqueo usa TestClient sin context manager (un event loop por peticion), asi que pasa igual sin run_in_threadpool; F-3 quedan lecturas de BD sincronas en el event loop en las rutas de error y en el 409 de leads.py; F-4 un falso conflicto permanente con codigos de estado historicos (estado_anterior crudo frente a expected_state canonico); F-5 ninguna prueba de la ruta comprueba la publicacion SNS en BackgroundTasks solo con created. Minor F-6: el 409 del tablero no tiene prueba. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-01.json.
- 2026-12-20 (developer, other-202612202340-developer-sup59bf58): DECISION: rework de CRM-PROD-HARDENING-1 corrigiendo F-1..F-6 (liberar submission_token ante excepcion de S3/BD, portal compartido en la prueba de no-bloqueo, run_in_threadpool en rutas de error y 409, normalizar estados historicos en _ensure_expected_state_matches, pruebas de ruta de BackgroundTasks y 409 del tablero). SHA 1a59399a1a67, PR #226, CI verde. Evidencia: evidence/CRM-PROD-HARDENING-1/developer/developer-02.json.
- 2026-12-21 (reviewer, other-202612210008-reviewer-sup315b50): DECISION: APPROVED la revision de CRM-PROD-HARDENING-1 en 1a59399 (tree a773695, PR #226, CI run 50697843537 verde). F-1..F-6 corregidos y verificados en el diff y con pruebas (109 passed localmente). Solo hallazgos info: F-7 statement_timeout 10 s global, F-8 publicador lento no medido, F-9 deduplicador por proceso. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-02.json.

## Bloqueos
- Ninguno.
