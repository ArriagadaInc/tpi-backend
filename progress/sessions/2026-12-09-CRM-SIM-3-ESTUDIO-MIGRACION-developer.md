# Sesion archivada: CRM-SIM-3-ESTUDIO-MIGRACION-developer

- Archivada: 2026-12-09T16:08:26Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-SIM-3-ESTUDIO-MIGRACION
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-09T15:35:51Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-04-CRM-SIM-2-SIN-LEAD-closure.md

## Estado reciente
- DECISION (DEVELOPER, 2026-12-09, other-202612091532-developer-sup89f53f): CRM-SIM-3-ESTUDIO-MIGRACION implementada (clase D). Migracion 012 create/drop de tpi.estudios_pension con preflight, checks de forma/tamano JSONB (CASE para arreglo 1..10), FK ON DELETE CASCADE, indices parciales, COMMENT de datos personales y GRANT SELECT/INSERT/UPDATE/DELETE solo a tpi_app. Bootstrap (init_test_database.py), dev_reset_leads.py (inspeccion + borrado hijos primero) y docs/database actualizados. Pruebas de contrato e integracion nuevas + test_dev_reset_leads actualizado. PR #165 (edc2485) con CI verde (5/5). Evidencia: evidence/CRM-SIM-3-ESTUDIO-MIGRACION/developer/developer-01.json. AC-6 pendiente de aplicacion humana en AWS DEV.
- DECISION (REVIEWER, 2026-12-03, claude-202612032355-reviewer-supcdc815): CANDIDATE_REVIEW APPROVED para e09cc5e (tree 046a86b0 = reviewed_tree). Publish run 47229588354 success; digests app 2becd6a6 / caddy 0f963bfb ACTIVE con scan COMPLETE sin hallazgos; bundle domain-locked f8e7c303 reconstruido con el mismo sha256; S3 checksum y AV SourceBundle coinciden; LKG sano con digests presentes en ECR; plan version-only. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/reviewer/candidate_review-01.json. AC-7 pendiente de aceptacion humana.
- DECISION (DEPLOYER, 2026-12-04, claude-202612040001-deployer-sup30bd8d): cutover version-only de `h3-crm-sim-2-sin-lead-e09cc5e-domainlocked-r1` a tpi-backoffice-dev-green. Preflight PASS (cuenta 821656895812, env Ready/Green/Ok con el LKG h3-crm-sim-1, AV y digests de candidata y LKG presentes, Promote deshabilitado). Un unico update-environment aceptado 00:03:54Z; convergio 00:04:27Z; final Ready/Green/Ok con la VersionLabel aprobada; cadena VersionLabel -> AV SourceBundle -> S3 ChecksumSHA256 -> digests verificada; eventos sin WARN/error. Sin rollback. Conteos de logs y smoke HTTP quedan para VERIFYING. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/deployment-01.json. Transicion `deploy_succeeded`.
- DECISION (DEPLOYER, 2026-12-04, claude-202612040001-deployer-sup30bd8d): VERIFYING, paquete de verificacion para el humano. Smoke HTTP no autenticado (urllib, TLS por defecto, sin seguir redirects): public_https 200, backoffice_login 200, api_catalogs 200, /simulador sin sesion 307 -> /login, /leads sin sesion 307 -> /login, app.css 200 y simulador_wizard.js 200 (hashes servidos identicos a los de CRM-SIM-1; `git diff 6a2c46c e09cc5e -- app/web/static` vacio), sin redirect a dominios legacy. Conteos de logs desde el cutover (00:03:54Z, stdouterr.log): los 8 patrones de policies.yaml = 0; control GET = 18 (hay ingesta); Traceback = 0. Pendiente el humano: AC-7 (a)-(g) en AWS DEV (escritorio y celular, tema claro y oscuro, como Socio y como Coordinador); en (d) confirmar que el PDF se descarga, lo que prueba el INSERT con id_lead NULL en la base real. Cuando acepte: `python scripts/harness/approve.py accept --decision accept --criteria AC-7`. Luego el Deployer registra `--kind verification` y `verified`.
- DECISION (DEPLOYER, 2026-12-04, claude-202612040035-deployer-supf40b4f): VERIFYING final tras acceptance-01 (AC-7 aceptado por el humano). Re-observado: environment Ready/Green/Ok con la VersionLabel aprobada, DateUpdated 00:04:27Z sin cambios, eventos sin WARN/error; 8 patrones de logs = 0 desde 00:03:54Z; smoke HTTP 8/8 PASS (/simulador y /leads sin sesion 307 a /login). Sin escrituras AWS. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/verification-01.json. Transicion `verified`.
- 2026-12-04: Tarea CRM-SIM-2-SIN-LEAD cerrada; resumen en tasks/completed/CRM-SIM-2-SIN-LEAD.yaml

## Bloqueos
- Ninguno.
