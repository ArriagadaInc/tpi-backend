# Sesion archivada: CRM-PROD-HARDENING-1-reviewer

- Archivada: 2026-12-20T23:39:50Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-PROD-HARDENING-1
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-20T23:35:34Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-20-CRM-PROD-HARDENING-1-developer.md

## Estado reciente
- 2026-12-20 (deployer, other-202612201742-deployer-supea61b9): DECISION: cutover de CRM-EMBUDO-4-AJUSTES a tpi-backoffice-dev-green con un unico update-environment version-only a h3-crm-embudo-4-ajustes-26184e9-domainlocked-r1 (aceptado 17:44:01Z, completado 17:44:35Z). Preflight PASS (cuenta/region, LKG observado h3-crm-embudo-4-dashboard-1773220-domainlocked-r1 Ready/Green/Ok, AV candidata y del LKG, 4 digests ACTIVE en ECR, Promote deshabilitado). Final Ready/Green/Ok con VersionLabel exacta tras transicion de salud transitoria Ok->Info->Ok; cadena VersionLabel -> AV SourceBundle -> S3 ChecksumSHA256 IAit/9Uu... verificada; sin WARN/errores EB, sin rollback ni reintentos. Evidencia: evidence/CRM-EMBUDO-4-AJUSTES/deployment/deployment-01.json. Se aplica deploy_succeeded (siguiente: VERIFYING, smoke y observabilidad).
- 2026-12-20 (deployer, other-202612201742-deployer-supea61b9): DECISION: VERIFYING de CRM-EMBUDO-4-AJUSTES, verificacion tecnica PASS (evidence/CRM-EMBUDO-4-AJUSTES/deployment/verification-01.json). Smoke sin credenciales PASS (public 200, login 200, catalogs 200, /leads 307 a /login, /dashboard sin sesion 403 fail-closed, css 200, sin dominio legacy). Conteos de logs desde 17:44:01Z: 0 en todos los indicadores fuertes y debiles y 0 Traceback; clasificacion sin coincidencias. Sin escrituras AWS ni rollback en VERIFYING.
- 2026-12-20 (deployer, other-202612201751-deployer-supdbc18b): DECISION: cold start en VERIFYING contrastado con filesystem/Git: verification-01.json existe (PASS), origin/main == release_sha 26184e9 y no hay evidencia `acceptance`. Se cumple la guard `verification_passed` salvo la aceptacion humana (AC-1..AC-5 y AC-7 pendientes), asi que NO se aplica `verified`. El humano debe ejecutar en su terminal: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5,AC-7` tras la comprobacion visual en AWS DEV (Socio, 1366/768/375 px, claro/oscuro; confirmar F-3: granularidad sola no abre el desplegable). Luego el Deployer aplica `verified`.
- 2026-12-20 (deployer, other-202612201832-deployer-supf4e0a3): DECISION: cold start en VERIFYING. Contrastado con filesystem/Git/evidencia: acceptance-01.json (approve.py, interactivo, decision accepted, 2026-12-20T18:32:13Z) cubre AC-1, AC-2, AC-3, AC-4, AC-5 y AC-7; AC-6 (automated) esta `met` en verification-01.json (PASS); origin/main == release_sha 26184e9. Se cumple la guard `verification_passed`; se aplica `verified` (DONE cierra la tarea).
- 2026-12-20: Tarea CRM-EMBUDO-4-AJUSTES cerrada; resumen en tasks/completed/CRM-EMBUDO-4-AJUSTES.yaml
- 2026-12-20 (reviewer, other-202612202335-reviewer-sup6a29c1): DECISION: REJECTED la revision de CRM-PROD-HARDENING-1 en bbf794e (tree 5fa09c4, PR #226, CI run 50694217938 verde). Hallazgos major: F-1 el submission_token no se libera ante excepciones de S3/BD (el reintento da 303 sin guardar la nota); F-2 la prueba de no-bloqueo usa TestClient sin context manager (un event loop por peticion), asi que pasa igual sin run_in_threadpool; F-3 quedan lecturas de BD sincronas en el event loop en las rutas de error y en el 409 de leads.py; F-4 un falso conflicto permanente con codigos de estado historicos (estado_anterior crudo frente a expected_state canonico); F-5 ninguna prueba de la ruta comprueba la publicacion SNS en BackgroundTasks solo con created. Minor F-6: el 409 del tablero no tiene prueba. Evidencia: evidence/CRM-PROD-HARDENING-1/reviewer/review-01.json.

## Bloqueos
- Ninguno.
