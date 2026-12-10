# Sesion archivada: CRM-SIM-3-candidate-review

- Archivada: 2026-12-09T23:17:59Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-SIM-3-ESTUDIO-PENSION
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-09T23:14:50Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-09-CRM-SIM-3-ESTUDIO-PENSION-candidate.md

## Estado reciente
- DECISION: Reviewer (claude-202612092226-reviewer-sup81c7a6) rechaza PR 174 en 965c6ee (evidence/CRM-SIM-3-ESTUDIO-PENSION/reviewer/review-01.json). CI verde, pero guardar no comprueba que el estudio abierto (estudio_id) pertenezca al lead de la ruta (AC-11, major); eliminar responde 403 antes que 404 y sin alcance del lead (minor).
- DECISION: Rework (0bf25ea) corrige R1/R2/R3: EstudioPensionService.guardar comprueba pertenece_a_ruta antes de actualizar (copia propia si no coincide); _eliminar_estudio_guardado resuelve visibilidad 404 antes que permiso 403 y aplica el alcance del lead. Tests nuevos en tests/unit/test_estudio_pension_guardar.py. CI PR #174 verde en 0bf25ea.
- DECISION: Deployer (claude-202612092248-deployer-supd9db2c) mergea PR 174 con merge_reviewed_pr.py: release_sha e4548b7, arbol f08f4bc igual al revisado (evidence/CRM-SIM-3-ESTUDIO-PENSION/deployment/merge-01.json).
- DECISION: Deployer (claude-202612092302-deployer-sup13cb09) prepara el candidate de e4548b7: imagenes del publish run 48424661162 (scan 0 HIGH/CRITICAL), bundle domain-locked reproducible sha256 c64fe615..., S3 content-addressed y AV h3-crm-sim-3-estudio-pension-e4548b7-domainlocked-r1 (UNPROCESSED). LKG observado: h3-crm-calidad-3-refactor-simulador-1e5426a-domainlocked-r1 (digests presentes en ECR). Un segundo dispatch de publish (run 48426651146) fallo inofensivamente por tag inmutable ya existente. Evidencia: evidence/CRM-SIM-3-ESTUDIO-PENSION/deployment/candidate-01.json.
- DECISION: Reviewer (claude-202612092315-reviewer-sup7a73f7) aprueba el candidate de e4548b7 (evidence/CRM-SIM-3-ESTUDIO-PENSION/reviewer/candidate_review-01.json): arbol == revisado, publish run OK, digests ACTIVE con scan 0 HIGH/CRITICAL, bundle reproducido sha256 c64fe615..., S3/AV coinciden, LKG sano con digests en ECR. No se ejecuto dry-run de update-environment.
- NOTA: la migracion 012 (tpi.estudios_pension) es dependencia aplicada por el humano; el Harness no la verifica. El humano debe confirmarla antes del Human Gate.

## Bloqueos
- Ninguno.
