# Sesion archivada: CRM-EMBUDO-3-TABLERO-verifying

- Archivada: 2026-12-18T16:38:11Z
- Estado: VERIFYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: VERIFYING (rol: deployer)
- Tarea: CRM-EMBUDO-3-TABLERO
- Proximo paso: Deployer: observabilidad + smoke; si hay criterios humanos esperar approve.py accept; verified o verify_failed
- Ultima transicion: deploy_succeeded (DEPLOYING -> VERIFYING)
- Actualizado: 2026-12-18T16:35:57Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-18-CRM-EMBUDO-3-TABLERO-deploying.md

## Estado reciente
- 2026-12-18 (deployer, other-202612181614-deployer-sup2a8ad4): DECISION: candidate listo para release f4b8909346193b5aace5dba6591cad837c095606. Preflight PASS (cuenta 821656895812, us-east-2, environment Ready/Green/Ok con LKG h3-crm-ui-8-celular-y-adjuntos-9143ca9-domainlocked-r1, digests del LKG presentes, Promote deshabilitado). Se reutiliza el run de publish 50332436550 (workflow_dispatch, headSha = release, 7/7 success, ya completado al iniciar la sesion; no hubo segundo dispatch); scan HIGH/CRITICAL 0 en ambas imagenes; bundle domain-locked reproducible sha256 6ac7ada9; S3 y AV h3-crm-embudo-3-tablero-f4b8909-domainlocked-r1 (UNPROCESSED). Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/candidate-01.json. Se registra `candidate_ready`; sigue el Reviewer.
- DECISION: la migracion 014 no es verificable por el Deployer; queda como precondicion del Human Gate (la confirma el humano al aprobar).
- 2026-12-18 (reviewer, other-202612181618-reviewer-sup9ca3a3): DECISION: candidate APPROVED (cause null). Verificado de forma independiente: arbol release 1c74a104 == reviewed_tree, release_sha == origin/main, publish run 50332436550 success en el SHA, digests app f2a597e7 / caddy 369d37eb ACTIVE con scan sin hallazgos, bundle reconstruido sha256 6ac7ada9 identico, S3 checksum y AV SourceBundle coinciden, LKG h3-crm-ui-8-...-r1 Ready/Green/Ok con AV, bundle y digests presentes. Plan version-only y rollback de un intento conformes. Migracion 014 aditiva y compatible con el LKG. Evidencia: evidence/CRM-EMBUDO-3-TABLERO/reviewer/candidate_review-01.json.
- 2026-12-18 (deployer, other-202612181630-deployer-supa9fa9b): DECISION: cutover version-only exitoso. Preflight PASS (cuenta 821656895812, environment Ready/Green/Ok con LKG, AV candidata y LKG UNPROCESSED, digests candidata y LKG ACTIVE en ECR, S3 checksum coincide, Promote deshabilitado). Un solo update-environment a h3-crm-embudo-3-tablero-f4b8909-domainlocked-r1 (aceptado 16:32:33Z, update completado 16:33:10Z, Ready/Green/Ok, eventos solo INFO, sin rollback). Evidencia: evidence/CRM-EMBUDO-3-TABLERO/deployment/deployment-01.json. Se registra `deploy_succeeded`; sigue VERIFYING (smoke, logs y aceptacion humana AC-1 a AC-7).
- 2026-12-18 (deployer, other-202612181630-deployer-supa9fa9b): DECISION: verificacion tecnica PASS (verification-01.json). Environment Ready/Green/Ok con la VersionLabel aprobada; smoke no autenticado 5/5 (200, 200, 200, 200, 307 -> /login) sin redireccion a dominio legacy; conteos de logs desde 16:32:33Z: 0 en los 7 indicadores fuertes, 0 en hash -ACME y 0 Traceback. Sin rollback.
- PENDIENTE HUMANO (criterios AC-1 a AC-7, DEV, computador y celular): AC-1 tablero de 8 columnas, Cerrado y Perdido plegadas, sin desborde a 375/768/1366 px; AC-2 menu Mover a... con destinos permitidos; AC-3 columnas no validas no disponibles al arrastrar y retorno con mensaje si el servidor rechaza; AC-4 dialogo de motivo de perdida (seis motivos, detalle de 300 caracteres con otro, Confirmar deshabilitado sin motivo, Cancelar/Esc); AC-5 dialogo con teclado y a 375 px; AC-6 tarjetas en Perdido con motivo y "No se vuelve a abrir" ante no contactar; AC-7 ficha con estado actual y destinos permitidos, motivo con Perdido y funcionamiento sin JavaScript. Comando: `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5,AC-6,AC-7`. Luego el Deployer registra `verified`.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.

## Bloqueos
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
- BLOCKER: (resuelto) sesion AWS tpi-dev vencida en failure-01.json; pendiente confirmar migracion 014 en DEV antes del Human Gate.
