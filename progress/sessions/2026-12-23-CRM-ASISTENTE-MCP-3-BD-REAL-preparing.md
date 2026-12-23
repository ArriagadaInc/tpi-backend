# Sesion archivada: CRM-ASISTENTE-MCP-3-BD-REAL-preparing

- Archivada: 2026-12-23T13:02:37Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-ASISTENTE-MCP-3-BD-REAL
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: resolve_to_preparing (BLOCKED_HUMAN -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-23T12:46:52Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-23-CRM-ASISTENTE-MCP-3-BD-REAL-merge.md

## Estado reciente
- 2026-12-23 (developer, other-202612230301-developer-sup3c2da2): DECISION: el trabajo de CRM-ASISTENTE-MCP-3-BD-REAL ya esta implementado y commiteado en a7c02c7 (rama harness/CRM-ASISTENTE-MCP-3-BD-REAL-bd-real, PR #231 publicado). Verificado en local: test_domain_locked_bundle (incluye EXPECTED_BUNDLE_SHA256 eec1ea6e... y prueba del servicio mcp), test_assistant_llm_client, test_assistant_orchestrator, test_assistant_settings y test_assistant_web pasan. El CI del PR falla solo en Security Audit (pip-audit) por pillow==13.0.0 con CVE-2026-137940 (sin Fix Versions listado), ajena a esta tarea. No se corrige dentro del alcance: el constraint prohibe tocar requirements/** y pyproject.toml, y la politica exige allow_lockfile_update:true (la tarea no lo tiene). Sin gate verde no corresponde submit_for_review. BLOCKER registrado.
- 2026-12-23 (ORQUESTADOR INTERACTIVO): DECISION (HUMANO, 2026-12-23): se acepta una excepcion temporal de pip-audit para CVE-2026-137940 (vence 2027-01-31). Ya esta en main: PR #232, squash e388294, CI 6/6. El BLOCKER de Pillow queda resuelto.
- 2026-12-23 (ORQUESTADOR INTERACTIVO): INSTRUCCION para el Developer. Trabajar en el worktree .harness-worktrees/CRM-ASISTENTE-MCP-3-BD-REAL-developer-926c04f y escribir su ruta LITERAL en cada comando git (sin variables). (1) fetch y `git merge origin/main` en la rama de la tarea; sin rebase ni force push. Si chocan docs/BITACORA.md o CHANGELOG.md, conservar ambas entradas, la mas nueva arriba. (2) Agregar la entrada de CHANGELOG.md que pide AC-5: a7c02c7 no la trae. (3) No editar .github/**, requirements/** ni la excepcion. (4) Publicar la rama, esperar el CI del PR #231 en verde y seguir con submit_for_review.
- 2026-12-23 (reviewer, other-202612230346-reviewer-supae01fb): DECISION: review APPROVED de CRM-ASISTENTE-MCP-3-BD-REAL en el SHA 1b6cd8d (tree 4b387b2), PR #231, CI run 51238607647 6/6 verde en el SHA exacto. AC-1..AC-5 verificados criterio por criterio (servicio mcp identico al texto, IAM solo suma tpi-dev-mcp, deepseek-flash + thinking disabled, prompt con fecha Santiago/demo condicional/regla oculto, chip Pendientes de hoy); 60 pruebas locales PASS. AC-6 queda para aceptacion humana tras el despliegue. Hallazgos solo info (acople de red del mcp al backoffice, prueba de fecha sensible a medianoche, main local atrasado: el Deployer debe usar la plantilla del commit del release). Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/reviewer/review-01.json.
- 2026-12-23 (deployer, other-202612230349-deployer-sup46c78b): DECISION: PR #231 mergeado con merge_reviewed_pr.py (squash, release_sha 967db5f, release_tree 4b387b2 == reviewed_tree, parent e388294). Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/deployment/merge-01.json. Por ser change_class C (fuera de harness_deployable_classes) la transicion `merged` aplico merged_non_fast_path -> BLOCKED_HUMAN. Sin acceso AWS. Pendiente humano: `approve.py resolve --to <ESTADO>` (p. ej. PREPARING_DEPLOYMENT) si se autoriza el despliegue; el Deployer debe armar el bundle con la plantilla del commit 967db5f (hallazgo R-3).
- 2026-12-23 (deployer, other-202612231248-deployer-sup489e3a): DECISION: candidate listo para release 967db5f. Preflight OK (cuenta 821656895812, us-east-2; env Ready/Green/Ok con LKG h3-crm-asistente-mcp-2-926c04f-domainlocked-r1; AV, S3 y digests app/caddy del LKG presentes; Promote deshabilitado). Publish run 51336354974 success, scan 0 HIGH/CRITICAL. Bundle domain-locked armado con la plantilla del commit 967db5f (servicios api, backoffice, caddy y mcp), sha256 e49b1d83..., reproducible (2 construcciones identicas). S3 y AV h3-crm-asistente-mcp-3-967db5f-domainlocked-r1 (UNPROCESSED) creadas. Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/deployment/candidate-01.json. Aviso para Reviewer/humano: la imagen tpi-dev-mcp (digest fijado en la plantilla, construida fuera del repo) no fue verificada en ECR por el Deployer (restriccion de la tarea; aws_guard no la admite); su presencia y el pull via IAM son riesgo asumido. Tarea clase C por autorizacion humana (resolve a PREPARING_DEPLOYMENT).

## Bloqueos
- Ninguno.
