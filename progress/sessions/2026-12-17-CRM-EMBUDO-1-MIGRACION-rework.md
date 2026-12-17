# Sesion archivada: CRM-EMBUDO-1-MIGRACION-rework

- Archivada: 2026-12-17T13:45:00Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-1-MIGRACION
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: resume_development (REVIEW_REJECTED -> DEVELOPING)
- Actualizado: 2026-12-17T13:24:02Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-1-MIGRACION-review.md

## Estado reciente
- 2026-12-17 (deployer, claude-202612170052-deployer-sup8aed1c): cutover version-only a h3-crm-ui-8-celular-y-adjuntos-9143ca9-domainlocked-r1 (1 intento, sin option settings). Preflight PASS; convergencia ~33 s; Ready/Green/Ok con VersionLabel exacta; cadena label -> AV -> checksum S3 OlDQ+S/7... verificada. Eventos solo INFO. Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/deployment-01.json. Se registra `deploy_succeeded`; sigue VERIFYING (smoke, logs, aceptacion humana AC-1 a AC-3 en iPhone real).
- 2026-12-17 (deployer, claude-202612170052-deployer-sup8aed1c): VERIFYING tecnico PASS (smoke no autenticado 6/6, logs: 0 coincidencias en patrones y 0 Traceback, identidad de runtime completa). Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/verification-01.json. DECISION: no se registra `verified` hasta la aceptacion humana. Pendiente para el humano (`approve.py accept --decision accept --criteria AC-1,AC-2,AC-3`): AC-1 ficha del lead de 375 a 430 px sin desplazamiento lateral en iPhone real; AC-2 texto de Estudios guardados centrado en celular y computador; AC-3 sin JavaScript, selector de archivos con lo elegido y sin texto de arrastrar.
- 2026-12-17 (deployer, claude-202612170203-deployer-supd92261): aceptacion humana AC-1 a AC-3 registrada (acceptance-01). Environment re-observado Ready/Green/Ok con la VersionLabel aprobada, DateUpdated sin cambio; smoke 6/6 PASS. Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/verification-02.json. Se registra `verified`.
- 2026-12-17: Tarea CRM-UI-8-CELULAR-Y-ADJUNTOS cerrada; resumen en tasks/completed/CRM-UI-8-CELULAR-Y-ADJUNTOS.yaml
- 2026-12-17 (reviewer, claude-202612171318-reviewer-supb16167): DECISION: review REJECTED CRM-EMBUDO-1-MIGRACION en b1e5064 (PR #215, arbol 6c3ec040, CI verde run 50060625752). R1 major: scripts/sql/014_preview_embudo_estados.sql:64 usa motivo_perdida, que no existe antes de aplicar 014, asi que la vista previa falla en su uso previsto (AC-4); falta prueba que la ejecute sobre el esquema previo. R2 major: AC-2 exige "los seis motivos del embudo" y no estan definidos en ningun lado; pedir la lista al humano o confirmar que el CHECK se difiere. Forward, auditoria, idempotencia, reversa y privilegios correctos. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-01.json.
- 2026-12-17 (developer, other-202612171323-developer-sup65da5b): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED. R1 corregido: la vista previa `014_preview_embudo_estados.sql` ahora detecta la columna `motivo_perdida` y funciona sobre el esquema previo a 014 (sin la columna) y tambien despues (para la recorrida), ajustando solo la regla `perdido -> perdido`; agregadas pruebas de integracion que la ejecutan en ambos esquemas y la prueba unitaria del contrato. R2 queda como BLOCKER abierto para el humano (ver Bloqueos).

## Bloqueos
- CRM-EMBUDO-1-MIGRACION (AC-2): la tarea exige que los motivos validos sean «los seis del embudo» pero no los enumera (ni la tarea, ni el backlog ni `docs/`); solo se conocen cuatro (`no le interesa`, `datos erróneos`, `no contestó en 14 días`, `otro`). Pendiente del humano: dar la lista de los seis motivos para agregar el `CHECK` sobre `tpi.leads.motivo_perdida` (en esta migración o en la tarea del embudo), o confirmar que el `CHECK` se difiere a la tarea que introduce el embudo. No bloquea el código: la migración queda sin `CHECK` y el vocabulario lo gobierna la aplicación.
