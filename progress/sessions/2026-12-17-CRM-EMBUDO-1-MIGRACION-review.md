# Sesion archivada: CRM-EMBUDO-1-MIGRACION-review

- Archivada: 2026-12-17T13:22:48Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-EMBUDO-1-MIGRACION
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-17T13:19:37Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-1-MIGRACION-developer.md

## Estado reciente
- 2026-12-17 (reviewer, claude-202612170041-reviewer-sup9e3c1e): DECISION: candidate APPROVED CRM-UI-8 para release_sha 9143ca91 (arbol d9bdc117 == revisado). Verificados: run de publish success, digests ACTIVE, scan sin HIGH/CRITICAL, bundle reconstruido sha256 3a50d0f9 identico, S3 checksum, AV y LKG (CRM-UI-7, Ready/Green/Ok, digests presentes), plan version-only. Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/reviewer/candidate_review-01.json. Sigue el Human Gate.
- 2026-12-17 (deployer, claude-202612170052-deployer-sup8aed1c): cutover version-only a h3-crm-ui-8-celular-y-adjuntos-9143ca9-domainlocked-r1 (1 intento, sin option settings). Preflight PASS; convergencia ~33 s; Ready/Green/Ok con VersionLabel exacta; cadena label -> AV -> checksum S3 OlDQ+S/7... verificada. Eventos solo INFO. Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/deployment-01.json. Se registra `deploy_succeeded`; sigue VERIFYING (smoke, logs, aceptacion humana AC-1 a AC-3 en iPhone real).
- 2026-12-17 (deployer, claude-202612170052-deployer-sup8aed1c): VERIFYING tecnico PASS (smoke no autenticado 6/6, logs: 0 coincidencias en patrones y 0 Traceback, identidad de runtime completa). Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/verification-01.json. DECISION: no se registra `verified` hasta la aceptacion humana. Pendiente para el humano (`approve.py accept --decision accept --criteria AC-1,AC-2,AC-3`): AC-1 ficha del lead de 375 a 430 px sin desplazamiento lateral en iPhone real; AC-2 texto de Estudios guardados centrado en celular y computador; AC-3 sin JavaScript, selector de archivos con lo elegido y sin texto de arrastrar.
- 2026-12-17 (deployer, claude-202612170203-deployer-supd92261): aceptacion humana AC-1 a AC-3 registrada (acceptance-01). Environment re-observado Ready/Green/Ok con la VersionLabel aprobada, DateUpdated sin cambio; smoke 6/6 PASS. Evidencia: evidence/CRM-UI-8-CELULAR-Y-ADJUNTOS/deployment/verification-02.json. Se registra `verified`.
- 2026-12-17: Tarea CRM-UI-8-CELULAR-Y-ADJUNTOS cerrada; resumen en tasks/completed/CRM-UI-8-CELULAR-Y-ADJUNTOS.yaml
- 2026-12-17 (reviewer, claude-202612171318-reviewer-supb16167): DECISION: review REJECTED CRM-EMBUDO-1-MIGRACION en b1e5064 (PR #215, arbol 6c3ec040, CI verde run 50060625752). R1 major: scripts/sql/014_preview_embudo_estados.sql:64 usa motivo_perdida, que no existe antes de aplicar 014, asi que la vista previa falla en su uso previsto (AC-4); falta prueba que la ejecute sobre el esquema previo. R2 major: AC-2 exige "los seis motivos del embudo" y no estan definidos en ningun lado; pedir la lista al humano o confirmar que el CHECK se difiere. Forward, auditoria, idempotencia, reversa y privilegios correctos. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-01.json.

## Bloqueos
- Ninguno.
