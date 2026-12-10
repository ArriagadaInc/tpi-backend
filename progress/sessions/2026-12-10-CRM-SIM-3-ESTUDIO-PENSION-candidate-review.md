# Sesion archivada: CRM-SIM-3-ESTUDIO-PENSION-candidate-review

- Archivada: 2026-12-10T03:22:11Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-SIM-3-ESTUDIO-PENSION
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-10T02:26:34Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-10-CRM-SIM-3-ESTUDIO-PENSION-candidate.md

## Estado reciente
- DECISION: Reviewer (claude-202612100207-reviewer-supb6adc4) APRUEBA PR 175 sobre b7ee24b (tree b132285, CI run 48452248897 verde, evidencia review-03). Rework F1-F6 correcto y dentro del scope; F7 cosmetico pendiente de AC-15 d.
- NOTA (texto de AC-15 k): el Runner (`advisor`) no tiene simulador, igual que AC-11 (`SimuladorService.can_simulate` = Socio o executive/coordinator; sin lead solo Coordinador y Socio): todas sus rutas dan 403/404 y fallan cerradas, no es un defecto. El Orquestador reformulo AC-15 (k) en `tasks/current.yaml` para que el caso «abrir el estudio de otro autor, guardar copia propia y no poder eliminarlo» se pruebe con Coordinador. Ya verificado en DEV: el original del otro autor queda intacto y la fila ajena no ofrece «Eliminar».
- NOTA (worktree del Developer en el rework): `state.json` conserva el worktree `.harness-worktrees/CRM-SIM-3-ESTUDIO-PENSION-developer-ec1d318` de la ronda anterior (limpio) y `guard.py` toma el PRIMER worktree de Developer registrado, asi que negaria `git commit`/`push` desde uno nuevo. ANTES de crear el nuevo: retirar el viejo con `python scripts/harness/worktree.py remove --name CRM-SIM-3-ESTUDIO-PENSION-developer-ec1d318`, verificar con `worktree.py list` y crear el nuevo desde origin/main. En `git -C`/`cd` usar la ruta LITERAL del worktree (sin variables ni `&&`).
- NOTA (aws_guard en el segundo despliegue): `aws_guard` niega un segundo `update-environment` de cutover en la misma tarea («un release, una promocion»). Cuando el rework llegue a DEPLOYING el Deployer se detendra ahi: el humano decide entre mantenimiento del guard o correr el cutover aprobado en su terminal (receta en la memoria del Orquestador).
- DECISION: Deployer (claude-202612100210-deployer-sup94599f) mergeo PR 175 (release_sha 2883721, tree b132285 == reviewed_tree, merge-02) y preparo el candidate-02: publish run 48454758387 (scan HIGH/CRITICAL = 0), bundle domain-locked reproducible sha256 da28d309..., S3 key content-addressed y AV h3-crm-sim-3-estudio-pension-2883721-domainlocked-r1 (UNPROCESSED). LKG observado = h3-crm-sim-3-estudio-pension-e4548b7-domainlocked-r1 (Ready/Green/Ok, digests presentes en ECR). Pasa a CANDIDATE_REVIEW (Reviewer).
- DECISION: Reviewer (claude-202612100319-reviewer-sup9664ae) APRUEBA el candidate-02 (release_sha 2883721, tree b132285 == reviewed_tree, evidencia candidate_review-02): publish run 48454758387 success, digests ACTIVE con scan 0 HIGH/0 CRITICAL, bundle reproducido sha256 da28d309 == S3 checksum == AV, LKG e4548b7 sano y con digests en ECR, plan version-only. Pendiente del humano: confirmar migracion 012 antes del Human Gate.

## Bloqueos
- BLOCKER: esperando aceptacion humana de AC-15 (puntos a-n, con la migracion 012 aplicada). El humano ejecuta en su terminal: `python scripts/harness/approve.py accept --decision accept --criteria AC-15`. Luego el Deployer registra verification final y `verified`.
- BLOCKER: AC-15 rechazado (VERIFY_FAILED, defecto funcional, sin rollback). El humano decide la salida con `python scripts/harness/approve.py resolve --to DEVELOPING --reason "..."` tras el `escalate` del Deployer; el rework parte de los hallazgos F1 a F7 de «Estado reciente».
