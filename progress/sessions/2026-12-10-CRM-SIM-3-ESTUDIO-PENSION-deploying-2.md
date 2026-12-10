# Sesion archivada: CRM-SIM-3-ESTUDIO-PENSION-deploying

- Archivada: 2026-12-10T03:38:20Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-SIM-3-ESTUDIO-PENSION
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-10T03:31:56Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-10-CRM-SIM-3-ESTUDIO-PENSION-candidate-review.md

## Estado reciente
- NOTA (texto de AC-15 k): el Runner (`advisor`) no tiene simulador, igual que AC-11 (`SimuladorService.can_simulate` = Socio o executive/coordinator; sin lead solo Coordinador y Socio): todas sus rutas dan 403/404 y fallan cerradas, no es un defecto. El Orquestador reformulo AC-15 (k) en `tasks/current.yaml` para que el caso «abrir el estudio de otro autor, guardar copia propia y no poder eliminarlo» se pruebe con Coordinador. Ya verificado en DEV: el original del otro autor queda intacto y la fila ajena no ofrece «Eliminar».
- NOTA (worktree del Developer en el rework): `state.json` conserva el worktree `.harness-worktrees/CRM-SIM-3-ESTUDIO-PENSION-developer-ec1d318` de la ronda anterior (limpio) y `guard.py` toma el PRIMER worktree de Developer registrado, asi que negaria `git commit`/`push` desde uno nuevo. ANTES de crear el nuevo: retirar el viejo con `python scripts/harness/worktree.py remove --name CRM-SIM-3-ESTUDIO-PENSION-developer-ec1d318`, verificar con `worktree.py list` y crear el nuevo desde origin/main. En `git -C`/`cd` usar la ruta LITERAL del worktree (sin variables ni `&&`).
- NOTA (aws_guard en el segundo despliegue): `aws_guard` niega un segundo `update-environment` de cutover en la misma tarea («un release, una promocion»). Cuando el rework llegue a DEPLOYING el Deployer se detendra ahi: el humano decide entre mantenimiento del guard o correr el cutover aprobado en su terminal (receta en la memoria del Orquestador).
- DECISION: Deployer (claude-202612100210-deployer-sup94599f) mergeo PR 175 (release_sha 2883721, tree b132285 == reviewed_tree, merge-02) y preparo el candidate-02: publish run 48454758387 (scan HIGH/CRITICAL = 0), bundle domain-locked reproducible sha256 da28d309..., S3 key content-addressed y AV h3-crm-sim-3-estudio-pension-2883721-domainlocked-r1 (UNPROCESSED). LKG observado = h3-crm-sim-3-estudio-pension-e4548b7-domainlocked-r1 (Ready/Green/Ok, digests presentes en ECR). Pasa a CANDIDATE_REVIEW (Reviewer).
- DECISION: Reviewer (claude-202612100319-reviewer-sup9664ae) APRUEBA el candidate-02 (release_sha 2883721, tree b132285 == reviewed_tree, evidencia candidate_review-02): publish run 48454758387 success, digests ACTIVE con scan 0 HIGH/0 CRITICAL, bundle reproducido sha256 da28d309 == S3 checksum == AV, LKG e4548b7 sano y con digests en ECR, plan version-only. Pendiente del humano: confirmar migracion 012 antes del Human Gate.
- DECISION (HUMANO, registrada por el ORQUESTADOR INTERACTIVO): el humano autorizo el Human Gate del release 2883721 (approval-02) y, tras el DENIED de `aws_guard` («ya hubo un intento de cutover: un release, una promocion», sesion claude-202612100332-deployer-sup8e898a, auditoria 03:33:23Z), eligio la excepcion humana (opcion b): ejecuto UNA sola vez, en su terminal, el update-environment aprobado: `aws elasticbeanstalk update-environment --environment-name tpi-backoffice-dev-green --version-label h3-crm-sim-3-estudio-pension-2883721-domainlocked-r1 --profile tpi-dev --region us-east-2`. AWS lo acepto: DateUpdated 2026-12-10T03:35:15Z, Status Updating, VersionLabel exacta. Cuando el Orquestador lo reviso, el environment estaba Ready/Green/Info con esa version.
- INSTRUCCION para el Deployer (DEPLOYING): NO intentes otro `update-environment` (el guard lo negaria y el cutover ya esta hecho). Verifica con lecturas permitidas que tpi-backoffice-dev-green quede Ready/Green/Ok con la VersionLabel exacta, que la app corra la imagen aprobada (digests app 8f04a312... y caddy 116b641c...) y revisa eventos. Registra `deployment` con `update_accepted: true`, estado final y un `warnings`/`cutover` que diga que el update-environment lo ejecuto el humano por la excepcion del guard (no el Deployer) y que la auditoria de aws_guard muestra el intento denegado. Luego `deploy_succeeded` y sigue a VERIFYING (smoke de 11 pasos; AC-15 humano pendiente).

## Bloqueos
- Ninguno. El cutover del release 2883721 lo hizo el humano (excepcion del guard); el Deployer debe verificarlo y registrar el despliegue (ver INSTRUCCION en «Estado reciente»).
