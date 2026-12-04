# Sesion archivada: CRM-SIM-2-SIN-LEAD-prepare

- Archivada: 2026-12-03T21:45:01Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-SIM-2-SIN-LEAD
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: merged_deploy (MERGING -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-03T20:21:40Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-03-CRM-SIM-2-SIN-LEAD-merge.md

## Estado reciente
- DECISION (DEPLOYER, 2026-12-03, claude-202612032019-deployer-supf8240f): PR 159 mergeado con merge_reviewed_pr.py (squash, match-head-commit). release_sha e83baac4d6544085184d33136b45355076feb41e; arbol == reviewed_tree 4a00cea620fab79104871eb5dcb5892e99d7be2f; padre f45e926. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/merge-01.json.
- DECISION (DEPLOYER, 2026-11-18, claude-202611180205-deployer-sup9fba39): VERIFYING parcial, sin transicion. EB Ready/Green/Ok con la VersionLabel aprobada; smoke HTTP sin credenciales PASS (publico/login/catalogos 200, leads y simulador 307 a /login, dashboard 403; app.css y simulador_wizard.js servidos == release 6a2c46c). Conteos de logs desde 2026-10-28T20:37:48Z: todos 0 salvo `secret -bytes_read` = 8 (patron fuerte; GET control = 5155). Flapping Ok->Warning->Ok (1 min, cada 20-30 min) solo con la version nueva; en octubre solo hay INFO.
- DECISION (DEPLOYER, 2026-11-18, claude-202611180235-deployer-sup821bee): AC-5 ya aceptado por el humano (acceptance-01.json, 02:35:08Z). Reconteo `secret -bytes_read` desde 20:37:48Z = 8 (sin cambio; indicador fuerte, no se degrada). Sin transicion ni verification-*.json.
- ORQUESTADOR INTERACTIVO (2026-11-18, tras el PR 154 mergeado en 0e749e2, sincronizado en esta raiz de control): el BLOCKER de abajo queda SUPERADO por un cambio de regla, no por degradar un indicador. `harness/policies.yaml` y la guia `aws-observability` ya declaran los cuatro patrones fuertes como `password|cookie|secret|token -bytes_read -HTTP` (HUMANO abrio el alcance de mantenimiento `logs-app`; Authorization, Bearer, raw_payload y weak no cambian). Al retomar: reverifica con los patrones NUEVOS exactos de `policies.yaml` desde 2026-10-28T20:37:48Z; el conteo anterior `secret -bytes_read` = 8 ya no es un patron declarado. Contexto verificado por el orquestador (lineas leidas enmascaradas, solo lectura): las 8 eran lineas de acceso de uvicorn de robots que piden /secrets.json, /client_secrets.json o /.streamlit/secrets.toml (13, 14 y 16 de noviembre), todas 404; con `-HTTP` el conteo medido fue 0. Sobre el flapping Ok->Warning->Ok, datos objetivos (la clasificacion sigue siendo tuya): el primer Warning es de 2026-11-17T03:30:47Z, 19 dias despues del cutover (entre 2026-10-28T20:39Z y esa hora no hubo eventos de salud); cada Warning dura ~1 min y vuelve a Ok; el entorno estaba Ok/Green sin Causes, CPU 99,5% libre y carga 0,24; las rafagas de robots (404) fueron el 13, 14 y 16 y no coinciden en hora con los Warning; el humano acepto el AC-5 tras probar la pagina. La causa del flapping no esta confirmada. No repitas `update-environment` ni rollback.
- DECISION (DEPLOYER, 2026-11-18, claude-202611180319-deployer-sup0f9954): VERIFYING PASS. EB Ready/Green/Ok con la VersionLabel aprobada (instancia Ok, sin Causes). Conteos desde 2026-10-28T20:37:48Z con los patrones vigentes de policies.yaml: todos 0 (control GET = 4622). Smoke PASS; app.css y simulador_wizard.js servidos == release 6a2c46c. AC-5 aceptado por el humano. Flapping Ok->Warning->Ok: clasificado como no atribuible al release (primer Warning 19 dias despues del cutover, vuelve a Ok en ~1 min, sin causas, sin impacto en smoke); causa no confirmada, se recomienda investigarlo aparte. Evidencia: evidence/CRM-SIM-1-PAGINA-UNICA/deployment/verification-01.json. Transicion `verified`.
- 2026-11-18: Tarea CRM-SIM-1-PAGINA-UNICA cerrada; resumen en tasks/completed/CRM-SIM-1-PAGINA-UNICA.yaml

## Bloqueos
- BLOCKER (DEPLOYER, 2026-12-03, claude-202612032136-deployer-sup696ca7): el bloqueo de sesion AWS expirada quedo superado (identidad 821656895812 OK, preflight PASS: environment Ready/Green/Ok con el LKG h3-crm-sim-1-pagina-unica-6a2c46c-domainlocked-r1, digests del LKG ACTIVE, Promote deshabilitado). El publish de ECR para e83baac (run 47208660084) FALLO en Docker Build: `xcaddy build` no pudo verificar un modulo Go contra sum.golang.org (INTERNAL_ERROR de red externa, probablemente transitorio). No se publico ninguna imagen ni se creo bundle, S3 ni AV; environment sin mutar; workflow no relanzado. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/failure-01.json. Transicion preparation_failed (-> BLOCKED_HUMAN). El humano decide si relanzar el publish con el mismo source_sha.
