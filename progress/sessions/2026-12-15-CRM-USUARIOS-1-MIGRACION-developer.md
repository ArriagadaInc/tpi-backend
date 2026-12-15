# Sesion archivada: CRM-USUARIOS-1-MIGRACION-developer

- Archivada: 2026-12-15T17:37:57Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-USUARIOS-1-MIGRACION
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-15T16:48:16Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-15-CRM-SEGURIDAD-1-closure.md

## Estado reciente
- DECISION (DEVELOPER, 2026-12-15): CRM-USUARIOS-1-MIGRACION implementada y entregada a revision (PR #200, rama harness/CRM-USUARIOS-1-MIGRACION-usuarios, SHA 1e43f8a). Migracion 013 (forward + reversa) de tpi.usuarios con preflight, grants (tpi_app SELECT/INSERT/UPDATE sobre usuarios sin DELETE; INSERT/UPDATE sobre asesores sin DELETE), scripts/load_usuarios.py (carga del humano, conserva huella, simula por defecto, idempotente), bootstrap y docs/database + CHANGELOG. CI verde (6/6: Tests cobertura 91.34%, Lint & Format, Security Audit, Secret Scan, Docker Build, Release Tooling Validation). AC-1..AC-4 met; la aplicacion y la carga las hace el humano en AWS DEV (clase D). Evidencia: evidence/CRM-USUARIOS-1-MIGRACION/developer/developer-01.json.
- INSTRUCCION (orquestador interactivo, 2026-12-15, resuelta): escribe SOLO dentro de tu worktree, que ya esta creado y limpio: `C:\desarrollos\TPI\tpi_deep_agents\tpi-backend\.harness-worktrees\CRM-USUARIOS-1-MIGRACION-developer-5d9cd43` (rama `harness/CRM-USUARIOS-1-MIGRACION-usuarios`); no lo recrees. El intento anterior escribio `scripts\sql\013_create_usuarios.sql` en `...\tpi-backend\Users\dev\.harness-worktrees\...`, una ruta inventada que no existe, y el guard la nego. Usa esa ruta absoluta tal cual (sin anteponer `Users\dev` ni otro prefijo) o `git -C <esa ruta>`.
- DECISION: VERIFYING CRM-UI-5-AJUSTES (sesion claude-202612131807-deployer-sup658798): smoke HTTP sin credenciales PASS (7 checks, board.js servido con el reproceso de htmx); conteos de logs desde el cutover = 0 en todos los patrones; environment Ready/Green/Ok en h3-crm-ui-5-ajustes-c3b8f79-domainlocked-r1. Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-01.json.
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml
- 2026-12-15: Tarea CRM-SEGURIDAD-1 cerrada; resumen en tasks/completed/CRM-SEGURIDAD-1.yaml

## Bloqueos
- Ninguno.
