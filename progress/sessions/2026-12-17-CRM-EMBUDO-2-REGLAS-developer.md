# Sesion archivada: CRM-EMBUDO-2-REGLAS-developer

- Archivada: 2026-12-17T17:11:14Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-EMBUDO-2-REGLAS
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-17T15:57:08Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-17-CRM-EMBUDO-1-MIGRACION-closure.md

## Estado reciente
- 2026-12-17 (developer, other-202612171556-developer-sup9785d2): CRM-EMBUDO-2-REGLAS implementado en rama harness/CRM-EMBUDO-2-REGLAS-reglas (PR #217, SHA 0561451f4ad8). Embudo de 8 estados con reglas por perfil (Runner/Coordinador/Socio), motivo de pérdida obligatorio (detalle opcional ≤300) y agenda (en_tramite conserva en_tramite). Contrato legacy->nuevo en crm_states.py; reglas en crm_transitions.py. Gates locales ruff/black/mypy/bandit PASS; CI Lint/Tests/Security/Secret/Release PASS. BLOCKER: Docker Build del CI falla por drift de paquetes Alpine (busybox=1.37.0-r34 vs busybox-binsh-1.37.0-r31 de la imagen base), causa ajena a esta tarea clase A (requiere fix(docker) clase C); no bloquea el código pero impide CI 100% verde.
- 2026-12-17 (ORQUESTADOR INTERACTIVO, a partir de la maqueta del embudo aprobada por el humano): DECISION sobre R2 de CRM-EMBUDO-1-MIGRACION. Los seis motivos de perdida son, con estos valores exactos en tpi.leads.motivo_perdida: 'no le interesa', 'no contestó en 14 días', 'datos erróneos', 'se arrepintió en el trámite', 'pidió no ser contactado', 'otro'. Agregar en 014 un CHECK que acepte NULL (leads que no estan perdidos) o uno de esos seis, idempotente (solo si no existe), con prueba que acepte cada uno y rechace un valor fuera de la lista; la reversa lo elimina; documentar en docs/database. Con eso R2 queda resuelto sin enmendar AC-2. La conversion y la vista previa no cambian.
- 2026-12-17 (developer, other-202612171357-developer-sup7bf2c8): rework de CRM-EMBUDO-1-MIGRACION tras review REJECTED (ronda 2). R2 resuelto con la decision humana: agregado `CHECK` idempotente `leads_motivo_perdida_chk` en `014_create_embudo_estados.sql` (NULL o uno de los seis motivos); la reversa lo elimina con `DROP CONSTRAINT IF EXISTS`; `init_test_database.py` refleja el CHECK en la forma final. Prueba unitaria +1 (contrato del CHECK) y de integracion +1 (acepta los seis y rechaza un valor fuera de la lista). Documentacion al dia: `docs/database/02`, `03`, `04` y `docs/BITACORA.md`. La conversion y la vista previa no cambian. CI verde en 1eaf1c2 (PR #215, 6/6 jobs, cobertura 90.79%); evidencia `developer-03.json` registrada.
- 2026-12-17 (reviewer, claude-202612171428-reviewer-sup50fc1b): DECISION: review APPROVED CRM-EMBUDO-1-MIGRACION en 1eaf1c2 (PR #215, arbol f1e4748f, CI verde run 50074014359, 7 pruebas de integracion de 014 PASSED). R2 resuelto: CHECK idempotente leads_motivo_perdida_chk con los seis motivos, eliminado por la reversa, con prueba que rechaza un valor fuera de la lista. R4 info: la lista de motivos viene de la DECISION del orquestador (maqueta aprobada por el humano); el humano la confirma antes de aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/reviewer/review-03.json.
- 2026-12-17 (deployer, claude-202612171433-deployer-sup969962): DECISION: PR #215 mergeado (squash, match-head-commit 1eaf1c2) como release_sha e849e06 en main; release_tree == reviewed_tree f1e4748f. Clase D sin deploy (deploy_required=false): transicion merged -> DONE. Pendiente humano: confirmar la lista de los seis motivos (R4), correr 014_preview y aplicar 014 en AWS DEV. Evidencia: evidence/CRM-EMBUDO-1-MIGRACION/deployment/merge-01.json.
- 2026-12-17: Tarea CRM-EMBUDO-1-MIGRACION cerrada; resumen en tasks/completed/CRM-EMBUDO-1-MIGRACION.yaml

## Bloqueos
- Docker Build del CI (PR #217) falla por drift de paquetes Alpine: `busybox=1.37.0-r34` no resuelve contra `busybox-binsh-1.37.0-r31` de la imagen base `python:3.12.14-alpine3.24@sha256:b64631...`. Causa ajena a CRM-EMBUDO-2-REGLAS (clase A); requiere un commit `fix(docker)` clase C. Mientras tanto el CI no queda 100% verde.
