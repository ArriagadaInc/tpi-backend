# Sesion archivada: CRM-ASISTENTE-MCP-3-BD-REAL-review

- Archivada: 2026-12-23T03:49:02Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-ASISTENTE-MCP-3-BD-REAL
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-23T03:46:29Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-23-CRM-ASISTENTE-MCP-3-BD-REAL-developer-2.md

## Estado reciente
- 2026-12-21 (deployer, other-202612212038-deployer-sup7709e7): DECISION: VERIFYING de CRM-ASISTENTE-MCP-2-AJUSTES. Smoke no autenticado PASS (public 200, login 200 sin burbuja, catalogs 200, /leads 307 a /login, css y js estaticos 200 con el nuevo SVG y pre-line, /internal/mcp-demo 404, /asistente/estado sin sesion 401); environment Ready/Green/Ok en la VersionLabel aprobada; 8 indicadores de logs = 0 y Traceback = 0 desde 20:39:31Z. Evidencia: deployment/verification-01.json (PASS; AC-4 met; AC-1/2/3/5 pending_human). Pendiente: aceptacion humana de AC-5 en DEV (1366/768/375 px, tema claro y oscuro, como Socio/Coordinador): (a) burbuja con mayordomo solido anclada abajo a la derecha bajo el panel; (b) mayordomo palpitando con "Pensando..."; (c) respuestas escuetas en texto plano sin ** ni # ni tablas, con badges MCP; (d) sin desborde ni 5xx. Humano: python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-5. Despues: transition verified -> DONE.
- 2026-12-21: Tarea CRM-ASISTENTE-MCP-2-AJUSTES cerrada; resumen en tasks/completed/CRM-ASISTENTE-MCP-2-AJUSTES.yaml
- 2026-12-23 (developer, other-202612230301-developer-sup3c2da2): DECISION: el trabajo de CRM-ASISTENTE-MCP-3-BD-REAL ya esta implementado y commiteado en a7c02c7 (rama harness/CRM-ASISTENTE-MCP-3-BD-REAL-bd-real, PR #231 publicado). Verificado en local: test_domain_locked_bundle (incluye EXPECTED_BUNDLE_SHA256 eec1ea6e... y prueba del servicio mcp), test_assistant_llm_client, test_assistant_orchestrator, test_assistant_settings y test_assistant_web pasan. El CI del PR falla solo en Security Audit (pip-audit) por pillow==13.0.0 con CVE-2026-137940 (sin Fix Versions listado), ajena a esta tarea. No se corrige dentro del alcance: el constraint prohibe tocar requirements/** y pyproject.toml, y la politica exige allow_lockfile_update:true (la tarea no lo tiene). Sin gate verde no corresponde submit_for_review. BLOCKER registrado.
- 2026-12-23 (ORQUESTADOR INTERACTIVO): DECISION (HUMANO, 2026-12-23): se acepta una excepcion temporal de pip-audit para CVE-2026-137940 (vence 2027-01-31). Ya esta en main: PR #232, squash e388294, CI 6/6. El BLOCKER de Pillow queda resuelto.
- 2026-12-23 (ORQUESTADOR INTERACTIVO): INSTRUCCION para el Developer. Trabajar en el worktree .harness-worktrees/CRM-ASISTENTE-MCP-3-BD-REAL-developer-926c04f y escribir su ruta LITERAL en cada comando git (sin variables). (1) fetch y `git merge origin/main` en la rama de la tarea; sin rebase ni force push. Si chocan docs/BITACORA.md o CHANGELOG.md, conservar ambas entradas, la mas nueva arriba. (2) Agregar la entrada de CHANGELOG.md que pide AC-5: a7c02c7 no la trae. (3) No editar .github/**, requirements/** ni la excepcion. (4) Publicar la rama, esperar el CI del PR #231 en verde y seguir con submit_for_review.
- 2026-12-23 (reviewer, other-202612230346-reviewer-supae01fb): DECISION: review APPROVED de CRM-ASISTENTE-MCP-3-BD-REAL en el SHA 1b6cd8d (tree 4b387b2), PR #231, CI run 51238607647 6/6 verde en el SHA exacto. AC-1..AC-5 verificados criterio por criterio (servicio mcp identico al texto, IAM solo suma tpi-dev-mcp, deepseek-flash + thinking disabled, prompt con fecha Santiago/demo condicional/regla oculto, chip Pendientes de hoy); 60 pruebas locales PASS. AC-6 queda para aceptacion humana tras el despliegue. Hallazgos solo info (acople de red del mcp al backoffice, prueba de fecha sensible a medianoche, main local atrasado: el Deployer debe usar la plantilla del commit del release). Evidencia: evidence/CRM-ASISTENTE-MCP-3-BD-REAL/reviewer/review-01.json.

## Bloqueos
- Ninguno.
