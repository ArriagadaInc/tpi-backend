# Sesion archivada: CRM-EMBUDO-3-AJUSTES-developer

- Archivada: 2026-12-18T18:23:04Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-3-AJUSTES
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-18T17:50:09Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-TABLERO-closure.md

## Estado reciente
- 2026-12-18 (developer, other-202612181749-developer-supe910b5): Implementados los ajustes QA de CRM-EMBUDO-3-AJUSTES (AC-1 a AC-7): altura controlada del tablero, radios naturales y foco al cerrar el dialogo de perdida, mejora progresiva de motivo/detalle en la ficha, regla de bloqueo del estado `nuevo` para todo perfil, columna de origen sin `.board-col-no-drop` al arrastrar y adjuntos con nota vacia en `/leads/{id}/comments`. PR #221 con CI verde (6/6). Evidencia en evidence/CRM-EMBUDO-3-AJUSTES/developer/developer-01.json.
- 2026-12-18 (deployer, other-202612181630-deployer-supa9fa9b): DECISION: verificacion tecnica PASS (verification-01.json). Environment Ready/Green/Ok con la VersionLabel aprobada; smoke no autenticado 5/5 (200, 200, 200, 200, 307 -> /login) sin redireccion a dominio legacy; conteos de logs desde 16:32:33Z: 0 en los 7 indicadores fuertes, 0 en hash -ACME y 0 Traceback. Sin rollback.
- 2026-12-18 (deployer, other-202612181739-deployer-sup71d300): DECISION: aceptacion humana AC-1 a AC-7 registrada (approvals/acceptance-01.json, creada por approve.py). Se reconfirmo environment Ready/Green/Ok con la VersionLabel aprobada (DateUpdated sin cambio), smoke 5/5 repetido y conteos de logs 0 en los 8 indicadores y 0 Traceback sobre la ventana completa desde 16:32:33Z. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/verification-02.json. Se registra `verified`.
- (cerrado) PENDIENTE HUMANO (criterios AC-1 a AC-7, DEV, computador y celular): AC-1 tablero de 8 columnas, Cerrado y Perdido plegadas, sin desborde a 375/768/1366 px; AC-2 menu Mover a... con destinos permitidos; AC-3 columnas no validas no disponibles al arrastrar y retorno con mensaje si el servidor rechaza; AC-4 dialogo de motivo de perdida (seis motivos, detalle de 300 caracteres con otro, Confirmar deshabilitado sin motivo, Cancelar/Esc); AC-5 dialogo con teclado y a 375 px; AC-6 tarjetas en Perdido con motivo y "No se vuelve a abrir" ante no contactar; AC-7 ficha con estado actual y destinos permitidos, motivo con Perdido y funcionamiento sin JavaScript. Comando: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5,AC-6,AC-7`. Luego el Deployer registra `verified`.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- 2026-12-18: Tarea CRM-EMBUDO-3-TABLERO cerrada; resumen en tasks/completed/CRM-EMBUDO-3-TABLERO.yaml

## Bloqueos
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
