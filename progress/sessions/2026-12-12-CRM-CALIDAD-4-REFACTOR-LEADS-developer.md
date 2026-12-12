# Sesion archivada: CRM-CALIDAD-4-REFACTOR-LEADS-developer

- Archivada: 2026-12-12T06:50:23Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-CALIDAD-4-REFACTOR-LEADS
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-12T06:08:43Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-12-CRM-CALIDAD-2-SECRETOS-CI-closure.md

## Estado reciente
- DECISION (Developer, other-202612120607-developer-supaf5024): CRM-CALIDAD-4-REFACTOR-LEADS implementado. Caracterizacion AC-1 (25 pruebas en tests/unit/test_crm_calidad4_caracterizacion.py, commit e834f24/efd1ea4) y refactor (commit 1697d20) de lead_comment_append, _resolve_board_data y build_timeline_items; retiro del noqa y de 3 entradas del BASELINE. PR #185, head efd1ea4, CI 6 jobs verdes. Evidencia developer-02.json. Listo para revision.
- INSTRUCCION (ORQUESTADOR INTERACTIVO, 2026-12-12) para el Developer de CRM-CALIDAD-4-REFACTOR-LEADS. (A) Alcance de AC-1: la tarea se definio antes de que CRM-UI-3 agregara los estudios guardados al Seguimiento. La caracterizacion del orden de la linea de tiempo debe incluirlos (`build_study_timeline_items` + `merge_timeline_items` en app/web/presentation.py, tipo `study`, prioridad de desempate propia), incluido un empate exacto, y la funcion de leads.py que arma el historial (solo los muestra a quien ve «Estudios de pension» y si su lectura no fallo). Lee origin/main antes de escribir los valores esperados. (B) El CI ya tiene job «Secret Scan»: no dejes claves ni contrasenas literales nuevas en pruebas o docs (arma los valores en ejecucion o reutiliza los ya auditados). Si necesitas revisar o actualizar `.github/secrets.baseline`, hazlo con `PYTHONUTF8=1`. (C) Evita bloqueos de FORMA del guard, que detienen el turno: no uses `rm -rf` (usa `tempfile.TemporaryDirectory()`), ningun `git config` (ni de lectura), ningun texto con `boto3` o `aws` dentro de comandos de shell, `git commit`/`push` solo con la ruta literal del worktree (sin variables), y no pases rutas `/tmp` a Python nativo de Windows.
- DECISION: Deployer (claude-202612101319-deployer-sup24693d) registra la verificacion final `verification-02.json`: environment reconfirmado Ready/Green/Ok con la VersionLabel exacta; AC-1..AC-8 aceptados por el humano (acceptance-01.json; nota: la ficha del lead mide 377 px por las notas, ajeno a este cambio); AC-9 automatico. Emite `verified`.
- (resuelto) PENDIENTE HUMANO: revisar en AWS DEV AC-1..AC-8 (ficha del lead, simulador, Estudios guardados, fechas dd/mm/aaaa en pantallas/PDF/XLSX, 375 px) y ejecutar en su terminal `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5,AC-6,AC-7,AC-8`. Despues el Deployer registra la verificacion final y emite `verified`.
- 2026-12-10: Tarea CRM-UI-2-ESTUDIO-Y-FECHAS cerrada; resumen en tasks/completed/CRM-UI-2-ESTUDIO-Y-FECHAS.yaml
- 2026-12-11: Tarea CRM-UI-3-SEGUIMIENTO-Y-CACHE cerrada; resumen en tasks/completed/CRM-UI-3-SEGUIMIENTO-Y-CACHE.yaml
- 2026-12-12: Tarea CRM-CALIDAD-2-SECRETOS-CI cerrada; resumen en tasks/completed/CRM-CALIDAD-2-SECRETOS-CI.yaml

## Bloqueos
- Ninguno.
