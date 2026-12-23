# Sesion archivada: CRM-CALIDAD-5-deploying

- Archivada: 2026-12-19T19:11:05Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-CALIDAD-5-REFACTOR-DATOS
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-19T19:02:17Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-19-CRM-CALIDAD-5-candidate-review.md

## Estado reciente
- 2026-12-19 (reviewer, other-202612191828-reviewer-sup118da0): DECISION: APPROVED PR #222 en 5213526 (tree e0dd7ff). CI 6/6 verde en el SHA exacto (run 50522400320: 3000 passed, cobertura 91.26%, 7/7 integracion de caracterizacion PASSED contra PostgreSQL). AC-1..AC-4 PASS; AC-5 humano en VERIFYING. Hallazgo F-1 minor: assign_lead ahora hace commit tambien cuando devuelve False (antes rollback); sin efecto observable, restaurar en tarea futura. F-3 info: BITACORA via cierre del Harness. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/reviewer/review-01.json.
- 2026-12-19 (deployer, other-202612191833-deployer-supa9423c): DECISION: PR #222 mergeado con `merge_reviewed_pr.py` (squash, release_sha 4e4b6a8, padre 5e291a8). `git rev-parse 4e4b6a8^{tree}` = e0dd7ff = reviewed_tree. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/merge-01.json. Siguiente: transition merged.
- 2026-12-19 (deployer, other-202612191833-deployer-supa9423c): `transition merged` aplicado; estado PREPARING_DEPLOYMENT. BLOCKER: el primer paso del preflight (`aws_guard.py sts get-caller-identity`) fallo porque la sesion AWS del perfil tpi-dev expiro (exit 255, no es AccessDenied). No se ejecuto ninguna otra operacion AWS ni se transiciono. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/failure-01.json. Requiere que el humano reautentique tpi-dev y reanude PREPARING_DEPLOYMENT.
- 2026-12-19 (deployer, other-202612191837-deployer-sup896aa9): DECISION: reanudado PREPARING_DEPLOYMENT tras reautenticar el humano tpi-dev (el BLOCKER anterior quedo resuelto). Preflight PASS: cuenta 821656895812, us-east-2, environment Ready/Green/Ok en `h3-crm-embudo-3-ajustes-1122fa8-domainlocked-r1` (= LKG observado), AV del LKG UNPROCESSED, digests del LKG presentes en ECR, bundle del LKG intacto en S3, Promote deshabilitado. Publish run 50524897969 success para 4e4b6a8; scan HIGH/CRITICAL = 0 en ambas imagenes. Bundle domain-locked sha256 ab1a59e5... reproducible (2 construcciones). S3 key content-addressed (checksum verificado) y AV `h3-crm-calidad-5-refactor-datos-4e4b6a8-domainlocked-r1` UNPROCESSED creadas. Nota: el constructor exige la referencia ECR completa con registry (no `<repo>@<digest>`); el primer intento fallo en validacion local sin efectos. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/candidate-01.json. Siguiente: candidate_ready (Reviewer, otra sesion).
- 2026-12-19 (reviewer, other-202612191856-reviewer-sup37b81d): DECISION: candidate APPROVED (cause null). Arbol 4e4b6a8 = e0dd7ff = reviewed_tree; 4e4b6a8 = punta de origin/main. Publish run 50524897969 success en el SHA. Digests app 72bcb30f / caddy cad9ce08 ACTIVE, scan COMPLETE sin hallazgos. Bundle reconstruido de forma independiente: sha256 ab1a59e5... identico; S3 ChecksumSHA256 y AV SourceBundle coinciden. LKG `h3-crm-embudo-3-ajustes-1122fa8-domainlocked-r1` observado Ready/Green/Ok; su AV, bundle S3 y digests estan presentes. Plan solo version-label, rollback unico al LKG. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/reviewer/candidate_review-01.json. Siguiente: Human Gate.
- 2026-12-19 (deployer, other-202612191902-deployer-supbda679): DECISION: Human Gate aprobado para 4e4b6a8; preflight corto PASS (cuenta 821656895812, us-east-2, environment Ready/Green/Ok en el LKG, AV candidata UNPROCESSED con SourceBundle y checksum S3 esperados, digests del candidate y del LKG ACTIVE en ECR). Un unico `update-environment` version-only aceptado 19:05:32Z; convergencia en ~38 s con VersionLabel `h3-crm-calidad-5-refactor-datos-4e4b6a8-domainlocked-r1` y Ready/Green/Ok; eventos solo INFO; cadena de identidad verificada. Sin rollback. Evidencia: evidence/CRM-CALIDAD-5-REFACTOR-DATOS/deployment/deployment-01.json. Siguiente: deploy_succeeded; luego VERIFYING (smoke, conteos de logs, AC-5 humano).

## Bloqueos
- Ninguno.
