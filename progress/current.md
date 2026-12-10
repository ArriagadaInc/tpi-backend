# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: IDLE (rol: human)
- Tarea: ninguna
- Proximo paso: Humano elige tarea: python scripts/harness/approve.py activate --task <ID>
- Ultima transicion: close (DONE -> IDLE)
- Actualizado: 2026-12-10T03:44:58Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-10-CRM-SIM-3-ESTUDIO-PENSION-closure.md

## Estado reciente
- INSTRUCCION para el Deployer (DEPLOYING): NO intentes otro `update-environment` (el guard lo negaria y el cutover ya esta hecho). Verifica con lecturas permitidas que tpi-backoffice-dev-green quede Ready/Green/Ok con la VersionLabel exacta, que la app corra la imagen aprobada (digests app 8f04a312... y caddy 116b641c...) y revisa eventos. Registra `deployment` con `update_accepted: true`, estado final y un `warnings`/`cutover` que diga que el update-environment lo ejecuto el humano por la excepcion del guard (no el Deployer) y que la auditoria de aws_guard muestra el intento denegado. Luego `deploy_succeeded` y sigue a VERIFYING (smoke de 11 pasos; AC-15 humano pendiente).
- DECISION: Deployer (claude-202612100336-deployer-sup01d16c) verifico con lecturas el cutover hecho por el humano (excepcion del guard): environment Ready/Green/Ok con VersionLabel h3-crm-sim-3-estudio-pension-2883721-domainlocked-r1, cadena VersionLabel -> AV SourceBundle -> S3 ChecksumSHA256 (2ijTCTed... = bundle da28d309) coincide, eventos todos INFO. deployment-02 registrado (cutover ejecutado por el humano, intento denegado del guard declarado) y deploy_succeeded -> VERIFYING. Smoke de 7 endpoints PASS (200/307->/login), conteos de logs en 0 en los 8 patrones; verification-03 (result PASS) con AC-15 pending_human.
- PENDIENTE HUMANO (VERIFYING): aceptar AC-15 en AWS DEV (migracion 012 aplicada), escritorio y celular, tema claro y oscuro, como Socio y Coordinador (Runner solo en el punto k, que debe dar 403/404): puntos (a) a (n) de AC-15 en `tasks/current.yaml`. Luego, en tu terminal: `python scripts/harness/approve.py accept --decision accept --criteria AC-15` (o `reject` si hay desconformidades). El Deployer no ejecuta `verified` hasta que exista la aceptacion.
- DECISION: Deployer (claude-202612100343-deployer-sup74d317) encontro acceptance-02 (approve.py, accepted, AC-15, 2026-12-10T03:43:03Z; nota humana: F2 pendiente .table-wrap sin position:relative, no bloqueante). Repitio el smoke (login 200, simulador/estudios/leads 307 -> /login, css 200, catalogs 200) y registro verification-04 (PASS, AC-15 met por aceptacion humana). Transiciona `verified`.
- 2026-12-10: Tarea CRM-SIM-3-ESTUDIO-PENSION cerrada; resumen en tasks/completed/CRM-SIM-3-ESTUDIO-PENSION.yaml

## Bloqueos
- Ninguno.
