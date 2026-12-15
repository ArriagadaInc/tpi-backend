# Sesion archivada: CRM-SEGURIDAD-1-developer

- Archivada: 2026-12-13T23:59:30Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-SEGURIDAD-1
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-13T23:19:56Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-13-CRM-UI-5-AJUSTES-closure.md

## Estado reciente
- DECISION: CRM-SEGURIDAD-1 implementado (developer, sesion other-202612132314-developer-sup4b2ff9): login con limite de intentos (5 por (usuario,IP) / 20 por IP en 600s, configurable; 429 generico sin evaluar la clave; reset en exito), /openapi.json,/docs,/redoc deshabilitados, cabeceras de seguridad (CSP sin inline scripts ni externos, X-Frame-Options DENY, nosniff, Referrer-Policy, HSTS solo en desplegado) y htmx 1.9.12 local desde /static con sha384 anotado. Se movio el unico onerror inline (adjunto en imagen) a un listener delegado en app.js. CI PR #197 verde (6 jobs) sobre 80a89b0. Evidencia: evidence/CRM-SEGURIDAD-1/developer/developer-02.json. La verificacion visual (AC-1 mensaje real, AC-4 claro/oscuro y consola sin errores de CSP) es del smoke humano.
- INSTRUCCION para el Developer, CRM-SEGURIDAD-1 (ORQUESTADOR INTERACTIVO, 2026-12-13; son datos para no tropezar, no cambian los criterios): (1) El escaneo de secretos del CI marca cadenas de alta entropia: la linea de docs/BITACORA.md con la huella sha384 de htmx debe llevar `<!-- pragma: allowlist secret -->`, y si una prueba la compara, `# pragma: allowlist secret` en esa linea; no tocar .secrets.baseline (raiz, fuera de tu alcance). (2) Con CSP sin scripts en linea deja de ejecutarse el `onerror=` de app/web/templates/lead_detail_panel.html:338 (imagen de adjunto que falla): pasalo a un script propio para no perder ese aviso. Es el unico manejador en linea visto y htmx de unpkg es el unico recurso externo. (3) htmx 1.9.12 usa eval para hx-on, `js:` y filtros de hx-trigger: hoy no se usan; no habilitar `unsafe-eval`. (4) Guard: descargar htmx con una ruta literal dentro del worktree, sin variables, y no escribir en comandos ni payloads los nombres de las variables secretas.
- DECISION: deploy CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): cutover version-only a h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1 (release c3b8f79) aceptado en 1 intento y convergido en ~38 s; Ready/Green/Ok, VersionLabel exacta, cadena de identidad (AV SourceBundle, checksum S3, digests) coincide con approval-02; eventos solo INFO; sin rollback. Conteos de logs y smoke quedan para VERIFYING. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/deployment-01.json.
- DECISION: VERIFYING CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): smoke HTTP sin credenciales PASS (7 checks, board.js servido con el reproceso de htmx); conteos de logs desde el cutover = 0 en todos los patrones; environment Ready/Green/Ok en h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-01.json.
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml

## Bloqueos
- Ninguno.
