# Sesion archivada: CRM-EMBUDO-3-AJUSTES-reviewer-2

- Archivada: 2026-12-18T18:50:45Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-EMBUDO-3-AJUSTES
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-18T18:48:38Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-AJUSTES-developer-2.md

## Estado reciente
- 2026-12-18 (deployer, other-202612181739-deployer-sup71d300): DECISION: aceptacion humana AC-1 a AC-7 registrada (approvals/acceptance-01.json, creada por approve.py). Se reconfirmo environment Ready/Green/Ok con la VersionLabel aprobada (DateUpdated sin cambio), smoke 5/5 repetido y conteos de logs 0 en los 8 indicadores y 0 Traceback sobre la ventana completa desde 16:32:33Z. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/verification-02.json. Se registra `verified`.
- (cerrado) PENDIENTE HUMANO (criterios AC-1 a AC-7, DEV, computador y celular): AC-1 tablero de 8 columnas, Cerrado y Perdido plegadas, sin desborde a 375/768/1366 px; AC-2 menu Mover a... con destinos permitidos; AC-3 columnas no validas no disponibles al arrastrar y retorno con mensaje si el servidor rechaza; AC-4 dialogo de motivo de perdida (seis motivos, detalle de 300 caracteres con otro, Confirmar deshabilitado sin motivo, Cancelar/Esc); AC-5 dialogo con teclado y a 375 px; AC-6 tarjetas en Perdido con motivo y "No se vuelve a abrir" ante no contactar; AC-7 ficha con estado actual y destinos permitidos, motivo con Perdido y funcionamiento sin JavaScript. Comando: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5,AC-6,AC-7`. Luego el Deployer registra `verified`.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- 2026-12-18: Tarea CRM-EMBUDO-3-TABLERO cerrada; resumen en tasks/completed/CRM-EMBUDO-3-TABLERO.yaml
- 2026-12-18 (reviewer, other-202612181823-reviewer-sup15bbab): DECISION: CRM-EMBUDO-3-AJUSTES REJECTED en f11177a3 (PR #221, CI 6/6 verde). Blocker F-1: un adjunto con nota vacia genera '[ts] autor\n\n[adjunto:...]' y parse_lead_comments (split por '\n\n') cae en fallback: desaparecen todas las notas y adjuntos del timeline del lead (reproducido). Major F-2: faltan pruebas de ida y vuelta servicio->parser/render para AC-6. Minor F-3: 220px suelto en .board-kanban-scroll. Info F-4: pendingPerdidaCard en fallback sin close(). AC-1..AC-5 PASS; AC-6 y AC-7 FAIL. Evidencia: evidence/CRM-EMBUDO-3-AJUSTES/reviewer/review-01.json.
- 2026-12-18 (reviewer, other-202612181848-reviewer-sup9a7d6b): DECISION: CRM-EMBUDO-3-AJUSTES APPROVED en cc793f9 (PR #221, tree 6d387939, CI run 50362594393 6/6 verde). F-1..F-4 resueltos: nota vacia con adjunto queda en un bloque y parse_lead_comments no cae en fallback (pruebas de ida y vuelta servicio->parser y POST->ficha); token --board-kanban-chrome; fallback de closePerdidaDialog. AC-1..AC-7 PASS; 264 passed local --no-cov. Hallazgos solo info (F-5 preexistente, F-6 smoke visual humano). Evidencia: evidence/CRM-EMBUDO-3-AJUSTES/reviewer/review-02.json.

## Bloqueos
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
