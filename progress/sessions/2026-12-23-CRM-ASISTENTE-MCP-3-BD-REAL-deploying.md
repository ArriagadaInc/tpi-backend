# Sesion archivada: CRM-ASISTENTE-MCP-3-BD-REAL-deploying

- Archivada: 2026-12-23T13:23:26Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-ASISTENTE-MCP-3-BD-REAL
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-23T13:14:31Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-23-CRM-ASISTENTE-MCP-3-BD-REAL-candidate-review.md

## Estado reciente
- 2026-12-23 (ORQUESTADOR INTERACTIVO): INSTRUCCION para el Developer. Trabajar en el worktree .harness-worktrees/CRM-ASISTENTE-MCP-3-BD-REAL-developer-926c04f y escribir su ruta LITERAL en cada comando git (sin variables). (1) fetch y `git merge origin/main` en la rama de la tarea; sin rebase ni force push. Si chocan docs/BITACORA.md o CHANGELOG.md, conservar ambas entradas, la mas nueva arriba. (2) Agregar la entrada de CHANGELOG.md que pide AC-5: a7c02c7 no la trae. (3) No editar .github/**, requirements/** ni la excepcion. (4) Publicar la rama, esperar el CI del PR #231 en verde y seguir con submit_for_review.
- 2026-12-23 (reviewer, other-202612230346-reviewer-supae01fb): DECISION: review APPROVED de CRM-ASISTENTE-MCP-3-BD-REAL en el SHA 1b6cd8d (tree 4b387b2), PR #231, CI run 51238607647 6/6 verde en el SHA exacto. AC-1..AC-5 verificados criterio por criterio (servicio mcp identico al texto, IAM solo suma tpi-dev-mcp, deepseek-flash + thinking disabled, prompt con fecha Santiago/demo condicional/regla oculto, chip Pendientes de hoy); 60 pruebas locales PASS. AC-6 queda para aceptacion humana tras el despliegue. Hallazgos solo info (acople de red del mcp al backoffice, prueba de fecha sensible a medianoche, main local atrasado: el Deployer debe usar la plantilla del commit del release). Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/reviewer/review-01.json.
- 2026-12-23 (deployer, other-202612230349-deployer-sup46c78b): DECISION: PR #231 mergeado con merge_reviewed_pr.py (squash, release_sha 967db5f, release_tree 4b387b2 == reviewed_tree, parent e388294). Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/deployment/merge-01.json. Por ser change_class C (fuera de harness_deployable_classes) la transicion `merged` aplico merged_non_fast_path -> BLOCKED_HUMAN. Sin acceso AWS. Pendiente humano: `approve.py resolve --to <ESTADO>` (p. ej. PREPARING_DEPLOYMENT) si se autoriza el despliegue; el Deployer debe armar el bundle con la plantilla del commit 967db5f (hallazgo R-3).
- 2026-12-23 (deployer, other-202612231248-deployer-sup489e3a): DECISION: candidate listo para release 967db5f. Preflight OK (cuenta 821656895812, us-east-2; env Ready/Green/Ok con LKG h3-crm-asistente-mcp-2-926c04f-domainlocked-r1; AV, S3 y digests app/caddy del LKG presentes; Promote deshabilitado). Publish run 51336354974 success, scan 0 HIGH/CRITICAL. Bundle domain-locked armado con la plantilla del commit 967db5f (servicios api, backoffice, caddy y mcp), sha256 e49b1d83..., reproducible (2 construcciones identicas). S3 y AV h3-crm-asistente-mcp-3-967db5f-domainlocked-r1 (UNPROCESSED) creadas. Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/deployment/candidate-01.json. Aviso para Reviewer/humano: la imagen tpi-dev-mcp (digest fijado en la plantilla, construida fuera del repo) no fue verificada en ECR por el Deployer (restriccion de la tarea; aws_guard no la admite); su presencia y el pull via IAM son riesgo asumido. Tarea clase C por autorizacion humana (resolve a PREPARING_DEPLOYMENT).
- 2026-12-23 (reviewer, other-202612231303-reviewer-supcfa09d): DECISION: candidate_review APPROVED (cause null) del release 967db5f (tree 4b387b2 == revisado, en origin/main). Publish run 51336354974 success en el SHA; app 756a6605... y caddy bce72872... ACTIVE con scan 0 HIGH/CRITICAL; bundle reconstruido desde worktree del release_sha con sha256 e49b1d83... identico (servicios api, backoffice, caddy, mcp); S3 ChecksumSHA256 y SourceBundle de la AV coinciden; LKG h3-crm-asistente-mcp-2-926c04f observado Ready/Green/Ok, AV/S3/digests presentes; plan version-only y rollback unico al LKG conformes. Hallazgo menor CR-1: imagen tpi-dev-mcp 66cbc2a1... no verificable por agentes (lo confirma el humano en el Human Gate). Info: main local atrasado (CR-2), clase C via resolucion humana (CR-3). Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/reviewer/candidate_review-01.json.

- 2026-12-23 (deployer, other-202612231318-deployer-sup47eee9): DECISION: cutover version-only de CRM-ASISTENTE-MCP-3-BD-REAL a h3-crm-asistente-mcp-3-967db5f-domainlocked-r1 (release 967db5f). Preflight corto PASS (cuenta/region, env Ready/Green/Ok en el LKG, AV candidata y LKG UNPROCESSED, S3 checksum 5Jsdg/... igual, digests app/caddy del LKG ACTIVE). Un unico update-environment aceptado 13:20:24Z; EB "Environment update completed successfully" 13:21:02Z; Ready/Green/Ok con VersionLabel exacta en dos lecturas; sin eventos de error ni fallo de pull. Imagen tpi-dev-mcp no consultable por agentes (restriccion de la tarea): estado del contenedor mcp se confirma en VERIFYING. Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/deployment/deployment-01.json.

## Bloqueos
- Ninguno.
