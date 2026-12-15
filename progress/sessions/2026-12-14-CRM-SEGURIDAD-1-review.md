# Sesion archivada: CRM-SEGURIDAD-1-review

- Archivada: 2026-12-14T00:02:24Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-SEGURIDAD-1
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-14T00:00:24Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-13-CRM-SEGURIDAD-1-developer.md

## Estado reciente
- DECISION: review CRM-SEGURIDAD-1 REJECTED (sesion claude-202612132359-reviewer-supf40ffc, SHA 80a89b0, CI PR 197 verde, AC-1..AC-6 con codigo y pruebas; huella sha384 de htmx coincide): hallazgo major F-1, el guardia de intentos retiene memoria sin tope (claves nunca borradas, usuario sin largo maximo, is_blocked crea entradas) y permite agotar la memoria sin sesion. Evidencia: evidence/CRM-SEGURIDAD-1/reviewer/review-02.json (review-01 queda como borrador APPROVED superado).
- OBSERVACION para el Reviewer, CRM-SEGURIDAD-1 (ORQUESTADOR INTERACTIVO, 2026-12-13; hecho comprobado en el SHA 80a89b0, la severidad la decide el Reviewer): en app/security/login_guard.py las entradas de `_user_failures` nunca se eliminan (al vencer la ventana quedan vacias en el diccionario) y la clave incluye el usuario sin largo maximo. Prueba con una sola IP: tras 6 ventanas quedan 120 entradas retenidas; con usuarios de 100.000 caracteres son 12 MB, y Starlette admite campos de hasta 1 MB (unos 120 MB por hora y por IP, sin liberarse, en una instancia de 2 GB). La proteccion nueva permite agotar la memoria sin iniciar sesion. Arreglo esperable: descartar entradas vencidas o vacias, acotar o resumir el usuario en la clave y una prueba que falle sin eso.
- DECISION: deploy CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): cutover version-only a h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1 (release c3b8f79) aceptado en 1 intento y convergido en ~38 s; Ready/Green/Ok, VersionLabel exacta, cadena de identidad (AV SourceBundle, checksum S3, digests) coincide con approval-02; eventos solo INFO; sin rollback. Conteos de logs y smoke quedan para VERIFYING. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/deployment-01.json.
- DECISION: VERIFYING CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): smoke HTTP sin credenciales PASS (7 checks, board.js servido con el reproceso de htmx); conteos de logs desde el cutover = 0 en todos los patrones; environment Ready/Green/Ok en h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-01.json.
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml

## Bloqueos
- Ninguno.
