# Sesion archivada: CRM-SEGURIDAD-1-deploying

- Archivada: 2026-12-15T15:21:31Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-SEGURIDAD-1
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-15T15:09:44Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-14-CRM-SEGURIDAD-1-candidate-review.md

## Estado reciente
- DECISION: deploy CRM-SEGURIDAD-1 (sesion claude-202612151515-deployer-sup4b9ee0): preflight PASS; cutover version-only a h3-crm-seguridad-1-f5bab10-domainlocked-r1 (release f5bab10) aceptado en 1 intento y convergido en ~37 s; Ready/Green/Ok, VersionLabel exacta, cadena de identidad (AV SourceBundle, checksum S3, digests) coincide con approval-01; eventos solo INFO; sin rollback. Conteos de logs y smoke quedan para VERIFYING; AC-1 manual y AC-4 pendientes del humano. Evidencia: evidence/CRM-SEGURIDAD-1/deployment/deployment-01.json.
- DECISION: CANDIDATE_REVIEW CRM-SEGURIDAD-1 (sesion claude-202612140058-reviewer-supb3f88d): APPROVED. Arbol del release == revisado (3a9af602), publish run 49186902611 success, digests app/caddy ACTIVE con scan sin hallazgos, bundle reconstruido sha256 3ea9f6b8 == candidate, S3/AV/LKG coinciden, plan version-only con rollback unico al LKG. Pendiente humano tras el cutover: AC-1 manual y AC-4 en DEV. Evidencia: evidence/CRM-SEGURIDAD-1/reviewer/candidate_review-01.json.
- DECISION: deploy CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): cutover version-only a h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1 (release c3b8f79) aceptado en 1 intento y convergido en ~38 s; Ready/Green/Ok, VersionLabel exacta, cadena de identidad (AV SourceBundle, checksum S3, digests) coincide con approval-02; eventos solo INFO; sin rollback. Conteos de logs y smoke quedan para VERIFYING. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/deployment-01.json.
- DECISION: VERIFYING CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): smoke HTTP sin credenciales PASS (7 checks, board.js servido con el reproceso de htmx); conteos de logs desde el cutover = 0 en todos los patrones; environment Ready/Green/Ok en h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-01.json.
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml

## Bloqueos
- Ninguno.
