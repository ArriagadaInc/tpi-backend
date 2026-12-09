# Sesion archivada: CRM-SIM-2-SIN-LEAD-prepare

- Archivada: 2026-12-03T22:20:17Z
- Estado: PREPARING_DEPLOYMENT

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: PREPARING_DEPLOYMENT (rol: deployer)
- Tarea: CRM-SIM-2-SIN-LEAD
- Proximo paso: Deployer: preflight, publish ECR, bundle, S3, AV, plan; registrar candidate y candidate_ready
- Ultima transicion: resolve_to_preparing (BLOCKED_HUMAN -> PREPARING_DEPLOYMENT)
- Actualizado: 2026-12-03T21:49:53Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-03-CRM-SIM-2-SIN-LEAD-prepare.md

## Estado reciente
- DECISION (DEPLOYER, 2026-11-18, claude-202611180205-deployer-sup9fba39): VERIFYING parcial, sin transicion. EB Ready/Green/Ok con la VersionLabel aprobada; smoke HTTP sin credenciales PASS (publico/login/catalogos 200, leads y simulador 307 a /login, dashboard 403; app.css y simulador_wizard.js servidos == release 6a2c46c). Conteos de logs desde 2026-10-28T20:37:48Z: todos 0 salvo `secret -bytes_read` = 8 (patron fuerte; GET control = 5155). Flapping Ok->Warning->Ok (1 min, cada 20-30 min) solo con la version nueva; en octubre solo hay INFO.
- DECISION (DEPLOYER, 2026-11-18, claude-202611180235-deployer-sup821bee): AC-5 ya aceptado por el humano (acceptance-01.json, 02:35:08Z). Reconteo `secret -bytes_read` desde 20:37:48Z = 8 (sin cambio; indicador fuerte, no se degrada). Sin transicion ni verification-*.json.
- ORQUESTADOR INTERACTIVO (2026-11-18, tras el PR 154 mergeado en 0e749e2, sincronizado en esta raiz de control): el BLOCKER de abajo queda SUPERADO por un cambio de regla, no por degradar un indicador. `harness/policies.yaml` y la guia `aws-observability` ya declaran los cuatro patrones fuertes como `password|cookie|secret|token -bytes_read -HTTP` (HUMANO abrio el alcance de mantenimiento `logs-app`; Authorization, Bearer, raw_payload y weak no cambian). Al retomar: reverifica con los patrones NUEVOS exactos de `policies.yaml` desde 2026-10-28T20:37:48Z; el conteo anterior `secret -bytes_read` = 8 ya no es un patron declarado. Contexto verificado por el orquestador (lineas leidas enmascaradas, solo lectura): las 8 eran lineas de acceso de uvicorn de robots que piden /secrets.json, /client_secrets.json o /.streamlit/secrets.toml (13, 14 y 16 de noviembre), todas 404; con `-HTTP` el conteo medido fue 0. Sobre el flapping Ok->Warning->Ok, datos objetivos (la clasificacion sigue siendo tuya): el primer Warning es de 2026-11-17T03:30:47Z, 19 dias despues del cutover (entre 2026-10-28T20:39Z y esa hora no hubo eventos de salud); cada Warning dura ~1 min y vuelve a Ok; el entorno estaba Ok/Green sin Causes, CPU 99,5% libre y carga 0,24; las rafagas de robots (404) fueron el 13, 14 y 16 y no coinciden en hora con los Warning; el humano acepto el AC-5 tras probar la pagina. La causa del flapping no esta confirmada. No repitas `update-environment` ni rollback.
- DECISION (DEPLOYER, 2026-11-18, claude-202611180319-deployer-sup0f9954): VERIFYING PASS. EB Ready/Green/Ok con la VersionLabel aprobada (instancia Ok, sin Causes). Conteos desde 2026-10-28T20:37:48Z con los patrones vigentes de policies.yaml: todos 0 (control GET = 4622). Smoke PASS; app.css y simulador_wizard.js servidos == release 6a2c46c. AC-5 aceptado por el humano. Flapping Ok->Warning->Ok: clasificado como no atribuible al release (primer Warning 19 dias despues del cutover, vuelve a Ok en ~1 min, sin causas, sin impacto en smoke); causa no confirmada, se recomienda investigarlo aparte. Evidencia: evidence/CRM-SIM-1-PAGINA-UNICA/deployment/verification-01.json. Transicion `verified`.
- 2026-11-18: Tarea CRM-SIM-1-PAGINA-UNICA cerrada; resumen en tasks/completed/CRM-SIM-1-PAGINA-UNICA.yaml
- DECISION (HUMANO via orquestador interactivo, 2026-12-03T22:17Z, texto del humano: «acepto parpadeo»): para el release `e83baac4d6544085184d33136b45355076feb41e` de CRM-SIM-2-SIN-LEAD se acepta el parpadeo conocido `Ok/Warning` de `tpi-backoffice-dev-green` cuando la UNICA causa es memoria (`NN % of memory is in use`, t3.micro; ver docs/BITACORA.md 2026-12-03). Vale para el preflight de PREPARING_DEPLOYMENT, el cutover (DEPLOYING) y la verificacion (VERIFYING): ese Warning no es por si solo motivo de STOP; registralo en la evidencia como advertencia aceptada. NO cubre Degraded/Severe, otra causa, un update en curso, ni ninguna otra regla (LKG y digests, Promote deshabilitado, smoke, logs): esas siguen igual. Si no puedes confirmar la causa con `describe-instances-health`, dilo en la evidencia. Contexto: el humano reinicio la app (21:57:54Z) y la memoria siguio en 90-93 %.

- DECISION (DEPLOYER, 2026-12-03, claude-202612032217-deployer-sup9dc6fe): preflight FAIL, STOP. EB Ready/Yellow/Warning con flapping Ok<->Warning; la skill `aws-read-preflight` exige Ready/Green/Ok. La aceptacion del parpadeo de arriba solo consta en este archivo (cache, no fuente de verdad) y `harness/policies.yaml` / la skill no fueron modificadas para admitirla; no la aplico como excepcion. No relance el publish ni escribi nada en AWS/GitHub. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/failure-02.json. Transicion `preparation_failed` -> BLOCKED_HUMAN. Para continuar el humano debe formalizar la excepcion en policies/skill (mantenimiento) o dejar el environment en Green/Ok y resolver a PREPARING_DEPLOYMENT.

## Bloqueos
- BLOCKER: preflight de PREPARING_DEPLOYMENT no cumple Ready/Green/Ok (ver failure-02.json).
