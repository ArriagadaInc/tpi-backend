# Sesion archivada: CRM-USUARIOS-2-MODULO-deploying

- Archivada: 2026-12-15T22:10:33Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-USUARIOS-2-MODULO
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-15T22:04:12Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-15-CRM-USUARIOS-2-MODULO-candidate-review.md

## Estado reciente
- DECISION: cutover CRM-USUARIOS-2-MODULO (sesion claude-202612152206-deployer-supb31182): preflight PASS, un unico update-environment version-only a h3-crm-usuarios-2-91359c6-domainlocked-r1 (aceptado 22:08:18Z, completado 22:08:51Z), Ready/Green/Ok, cadena de identidad verificada, sin rollback. Evidencia: evidence/CRM-USUARIOS-2-MODULO/deployment/deployment-01.json. Siguiente: VERIFYING (smoke, conteos de logs y aceptacion humana AC-1..AC-5 con los tres perfiles).
- VERIFICACION F-6 (orquestador interactivo, 2026-12-15, salida pegada por el humano antes del gate): consulta de continuidad de identidad en DEV = 6 estudios con creador ajeno a tpi.usuarios, subjects `diego-operaciones` (5) y `dev-alvaro-operaciones` (1). Por los nombres corresponden a los dos Socios (ceo y cto); un Socio ve, edita y elimina todos los estudios (`SUPERUSER_ROLES`), asi que no se pierde acceso. Ningun estudio de Coordinador o Runner. Migracion 013 y carga de 7 usuarios: aplicadas en DEV el 2026-12-15 (salida del humano, documentada en PR 201). Anotar esto al cierre en BITACORA y docs/database.
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml
- 2026-12-15: Tarea CRM-SEGURIDAD-1 cerrada; resumen en tasks/completed/CRM-SEGURIDAD-1.yaml
- 2026-12-15: Tarea CRM-USUARIOS-1-MIGRACION cerrada; resumen en tasks/completed/CRM-USUARIOS-1-MIGRACION.yaml

## Bloqueos
- (resuelto) La migracion 013 y la carga de usuarios en DEV las confirmo el humano (ver VERIFICACION F-6) antes del gate.
