# Sesion archivada: CRM-EMBUDO-1-MIGRACION-review2

- Archivada: 2026-12-17T13:48:25Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-EMBUDO-1-MIGRACION
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-17T13:46:10Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-1-MIGRACION-rework.md

## Estado reciente
- 2026-12-17 (deployer, claude-202612170052-deployer-sup8aed1c): VERIFYING tecnico PASS (smoke no autenticado 6/6, logs: 0 coincidencias en patrones y 0 Traceback, identidad de runtime completa). Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/verification-01.json. DECISION: no se registra `verified` hasta la aceptacion humana. Pendiente para el humano (`approve.py accept --decision accept --criteria AC-1,AC-2,AC-3`): AC-1 ficha del lead de 375 a 430 px sin desplazamiento lateral en iPhone real; AC-2 texto de Estudios guardados centrado en celular y computador; AC-3 sin JavaScript, selector de archivos con lo elegido y sin texto de arrastrar.
- 2026-12-17 (deployer, claude-202612170203-deployer-supd92261): aceptacion humana AC-1 a AC-3 registrada (acceptance-01). Environment re-observado Ready/Green/Ok con la VersionLabel aprobada, DateUpdated sin cambio; smoke 6/6 PASS. Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/verification-02.json. Se registra `verified`.
- 2026-12-17: Tarea CRM-UI-8-CELULAR-Y-ADJUNTOS cerrada; resumen en tasks/completed/CRM-UI-8-CELULAR-Y-ADJUNTOS.yaml
- 2026-12-17 (reviewer, claude-202612171318-reviewer-supb16167): DECISION: review REJECTED CRM-EMBUDO-1-MIGRACION en b1e5064 (PR #215, arbol 6c3ec040, CI verde run 50060625752). R1 major: scripts/sql/014_preview_embudo_estados.sql:64 usa motivo_perdida, que no existe antes de aplicar 014, asi que la vista previa falla en su uso previsto (AC-4); falta prueba que la ejecute sobre el esquema previo. R2 major: AC-2 exige "los seis motivos del embudo" y no estan definidos en ningun lado; pedir la lista al humano o confirmar que el CHECK se difiere. Forward, auditoria, idempotencia, reversa y privilegios correctos. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-01.json.
- 2026-12-17 (developer, other-202612171323-developer-sup65da5b): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED. R1 corregido: la vista previa `014_preview_embudo_estados.sql` ahora detecta la columna `motivo_perdida` y funciona sobre el esquema previo a 014 (sin la columna) y tambien despues (para la recorrida), ajustando solo la regla `perdido -> perdido`; agregadas pruebas de integracion que la ejecutan en ambos esquemas y la prueba unitaria del contrato. R2 queda como BLOCKER abierto para el humano (ver Bloqueos).
- 2026-12-17 (reviewer, claude-202612171345-reviewer-sup53f00d): DECISION: review REJECTED CRM-EMBUDO-1-MIGRACION en 996d7c3 (PR #215, arbol 1e3d3aca, CI verde run 50065536012, pruebas de integracion de 014 PASSED). R1 corregido y verificado. R2 major sigue abierto: AC-2 «los seis motivos validos» no tiene respaldo y lo debe resolver el humano, no el Developer. R3 minor: la seccion Bloqueos decia «Ninguno» aunque la evidencia del Developer afirmaba que ahi estaba el bloqueo; el Reviewer lo agrego abajo. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-02.json.

## Bloqueos
- BLOCKER: CRM-EMBUDO-1-MIGRACION (AC-2): la tarea exige que los motivos validos sean «los seis del embudo», pero ni la tarea, ni el backlog, ni `docs/` los enumeran; solo se conocen cuatro (`no le interesa`, `datos erróneos`, `no contestó en 14 días`, `otro`). Pendiente del humano: entregar la lista de los seis (y entonces el Developer agrega el `CHECK` sobre `tpi.leads.motivo_perdida` en 014) o enmendar AC-2 para diferir el `CHECK` a la tarea del embudo. Sin esa decision, otro rework no puede cerrar R2 (ronda 2/3).
