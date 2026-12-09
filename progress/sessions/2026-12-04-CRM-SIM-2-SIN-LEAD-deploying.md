# Sesion archivada: CRM-SIM-2-SIN-LEAD-deploying

- Archivada: 2026-12-04T00:15:26Z
- Estado: DEPLOYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEPLOYING (rol: deployer)
- Tarea: CRM-SIM-2-SIN-LEAD
- Proximo paso: Deployer: aws_guard update-environment --version-label <aprobada>, esperar, registrar deployment
- Ultima transicion: human_approve (WAITING_HUMAN_APPROVAL -> DEPLOYING)
- Actualizado: 2026-12-04T00:01:23Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-03-CRM-SIM-2-SIN-LEAD-candidate-review.md

## Estado reciente
- DECISION (DEPLOYER, 2026-12-03, claude-202612032304-deployer-supe2521b): STOP sin relanzar el publish. Los runs 47208660084 y 47219779059 sobre e83baac terminaron en failure (scan ECR tpi-dev-app: HIGH=20, CRITICAL=0 segun el contexto del orquestador); origin/main sigue en e83baac y el PR 160 (arreglo de imagenes) sigue abierto, asi que relanzar reproduciria el fallo. No se escribio nada en AWS/GitHub; no hay candidate. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/failure-03.json. Transicion `preparation_failed` -> BLOCKED_HUMAN.
- DECISION (REVIEWER, 2026-12-03, claude-202612032336-reviewer-supe858ea): APPROVED PR 161 en 1a2dbcda (tree 046a86b0). Diff vs origin/main 9c2981e = solo CHANGELOG.md (+5), sin codigo; CI run 47227646571 verde (5 jobs) en el SHA exacto; ACs evaluados contra el arbol completo (PR 159 + PR 160). Evidencia: evidence/CRM-SIM-2-SIN-LEAD/reviewer/review-02.json. AC-7 queda para la aceptacion humana tras el despliegue.
- ORQUESTADOR INTERACTIVO (2026-12-03T23:40Z), para el DEPLOYER de este release (`e09cc5e98a4b8bfa85974d1ef268c854f9ca44f2`): contexto operativo, no cambia ninguna regla. El publish tarda unos 12 minutos. Esperalo EN PRIMER PLANO (repite la consulta del run hasta que termine; cada llamada puede durar hasta 10 minutos). No lo dejes en segundo plano ni cierres el turno mientras siga en curso: la sesion headless termina, el supervisor para por falta de avance y no queda nada registrado (paso hoy con claude-202612032236-deployer-supaf5eb3). El BLOCKER de abajo (e83baac) quedo superado por el PR 160 y este release nuevo. DEV esta en t3.small desde las 22:30Z.
- DECISION (DEPLOYER, 2026-12-03, claude-202612032338-deployer-sup448adb): PR 161 mergeado (squash, match-head 1a2dbcda) -> release `e09cc5e98a4b8bfa85974d1ef268c854f9ca44f2`, tree 046a86b0 = reviewed_tree (merge-02.json). Publish run 47229588354 success 6/6; scan ECR app 2becd6a6 y caddy 0f963bfb con HIGH=0 y CRITICAL=0. Bundle domain-locked f8e7c303 (reproducible; diff vs LKG solo 3 lineas image), S3 content-addressed y AV `h3-crm-sim-2-sin-lead-e09cc5e-domainlocked-r1` UNPROCESSED. LKG por observacion = h3-crm-sim-1-pagina-unica-6a2c46c-domainlocked-r1 (digests presentes en ECR). Nota para el Reviewer: DateUpdated del environment (22:29Z) es posterior al ultimo deploy; el orquestador lo atribuye al cambio de DEV a t3.small, no verificado por el Deployer. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/candidate-01.json. Transicion `candidate_ready`.
- DECISION (REVIEWER, 2026-12-03, claude-202612032355-reviewer-supcdc815): CANDIDATE_REVIEW APPROVED para e09cc5e (tree 046a86b0 = reviewed_tree). Publish run 47229588354 success; digests app 2becd6a6 / caddy 0f963bfb ACTIVE con scan COMPLETE sin hallazgos; bundle domain-locked f8e7c303 reconstruido con el mismo sha256; S3 checksum y AV SourceBundle coinciden; LKG sano con digests presentes en ECR; plan version-only. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/reviewer/candidate_review-01.json. AC-7 pendiente de aceptacion humana.
- DECISION (DEPLOYER, 2026-12-04, claude-202612040001-deployer-sup30bd8d): cutover version-only de `h3-crm-sim-2-sin-lead-e09cc5e-domainlocked-r1` a tpi-backoffice-dev-green. Preflight PASS (cuenta 821656895812, env Ready/Green/Ok con el LKG h3-crm-sim-1, AV y digests de candidata y LKG presentes, Promote deshabilitado). Un unico update-environment aceptado 00:03:54Z; convergio 00:04:27Z; final Ready/Green/Ok con la VersionLabel aprobada; cadena VersionLabel -> AV SourceBundle -> S3 ChecksumSHA256 -> digests verificada; eventos sin WARN/error. Sin rollback. Conteos de logs y smoke HTTP quedan para VERIFYING. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/deployment-01.json. Transicion `deploy_succeeded`.

## Bloqueos
- Ninguno.
