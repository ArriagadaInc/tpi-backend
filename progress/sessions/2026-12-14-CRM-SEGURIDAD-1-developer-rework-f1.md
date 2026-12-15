# Sesion archivada: CRM-SEGURIDAD-1-developer-rework-f1

- Archivada: 2026-12-14T00:13:48Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-SEGURIDAD-1
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: resume_development (REVIEW_REJECTED -> DEVELOPING)
- Actualizado: 2026-12-14T00:03:20Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-14-CRM-SEGURIDAD-1-review.md

## Estado reciente
- DECISION: rework F-1 de CRM-SEGURIDAD-1 (sesion other-202612140002-developer-sup52a115): corregido el hallazgo major de review-02 en app/security/login_guard.py — la clave interna resume el usuario con sha256 (casefold), is_blocked ya no crea entradas al consultar (dict + .get en vez de defaultdict) y las claves vencidas o con cola vacia se descartan en cada consulta. 3 pruebas nuevas (claves vencidas, sin entradas al consultar, username de 1 MB resumido); 25/25 PASS en el archivo, ruff/black/mypy/bandit verdes. Commit 6c1df32 publicado, PR #197 actualizado y CI verde (6 jobs). F-2 (info) queda para el smoke humano en DEV. Evidencia: evidence/CRM-SEGURIDAD-1/developer/developer-03.json.
- OBSERVACION para el Reviewer, CRM-SEGURIDAD-1, sobre el arreglo de F-1 (ORQUESTADOR INTERACTIVO, 2026-12-13; hecho comprobado en 6c1df32, la severidad la decide el Reviewer): la clave ahora es un hash y cada entrada es pequena, pero solo se depura la clave que se vuelve a consultar. Con una IP que prueba usuarios distintos, tras 6 ventanas siguen retenidas las 120 entradas vencidas (crecimiento lento, del orden de MB por dia y por IP, sin tope). El docstring dice que las vencidas «se descartan en cada consulta para no acumular entradas», y eso no ocurre con las que no se vuelven a consultar.
- DECISION: deploy CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): cutover version-only a h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1 (release c3b8f79) aceptado en 1 intento y convergido en ~38 s; Ready/Green/Ok, VersionLabel exacta, cadena de identidad (AV SourceBundle, checksum S3, digests) coincide con approval-02; eventos solo INFO; sin rollback. Conteos de logs y smoke quedan para VERIFYING. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/deployment-01.json.
- DECISION: VERIFYING CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): smoke HTTP sin credenciales PASS (7 checks, board.js servido con el reproceso de htmx); conteos de logs desde el cutover = 0 en todos los patrones; environment Ready/Green/Ok en h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-01.json.
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml

## Bloqueos
- Ninguno.
