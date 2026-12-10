# Sesion archivada: CRM-SIM-3-AJUSTES-candidate-review

- Archivada: 2026-12-10T10:45:21Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-SIM-3-AJUSTES
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-10T10:42:23Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-10-CRM-SIM-3-AJUSTES-preparing-deployment.md

## Estado reciente
- DECISION: Implementados los dos ajustes de CRM-SIM-3-AJUSTES: (1) la regla base de `.table-wrap` declara `position: relative` para contener al `.sr-only` (fin del desborde horizontal en celular, AC-1/AC-2); (2) el PDF del estudio compacta la maquetacion (interlineado de la leyenda del estudio, paddings/spaciados de sus tablas) y envuelve pie + leyenda + banda del logo en `KeepTogether`, de modo que 6 filas (3 Opcion I + 3 Opcion II) ocupan una sola pagina y de 1 a 10 filas ninguna pagina queda solo con el logo (AC-3). El PDF de una simulacion individual no cambia (AC-4).
- Pruebas nuevas: `tests/unit/test_table_wrap_css.py` (AC-2) y `tests/unit/test_estudio_pdf_maquetacion.py` (AC-3). Local (sin PostgreSQL/Docker): 123 unit tests passed (suite simulador/estudio/PDF/CSS); ruff/black/mypy PASS. CI PR #177 (SHA 7f86bc240248e3e2204f45fb67faa4c58926f36c): 5 jobs success.
- Evidencia registrada: `evidence/CRM-SIM-3-AJUSTES/developer/developer-01.json` (AC-1 y AC-3 `pending_verification`: confirmacion visual humana en AWS DEV; AC-2 y AC-4 `met`). PR #177 abierto contra main.
- DECISION: Reviewer (claude-202612101017-reviewer-supa62417) APPROVED PR #177 en 7f86bc2 (arbol 199e230): CI verde en el SHA exacto, diff dentro del alcance, AC-2/AC-4 cubiertos por pruebas; AC-1 y AC-3 quedan para la aceptacion humana visual. Evidencia: `evidence/CRM-SIM-3-AJUSTES/reviewer/review-01.json`.
- DECISION: Deployer (claude-202612101024-deployer-sup7d44b1) preparo el candidate de CRM-SIM-3-AJUSTES para el release SHA c6551f389e962b122f04f956ed11809adfde27fe (arbol == reviewed_tree): publish run 48525079362 success, scan HIGH/CRITICAL = 0 en ambas imagenes, bundle domain-locked reproducible (sha256 e31d9bf7...), S3 content-addressed y AV `h3-crm-sim-3-ajustes-c6551f3-domainlocked-r1` (UNPROCESSED) creados. LKG por observacion: `h3-crm-sim-3-estudio-pension-2883721-domainlocked-r1`, con AV y digests presentes. Sin mutar el runtime. Evidencia: `evidence/CRM-SIM-3-AJUSTES/deployment/candidate-01.json`.
- DECISION: Reviewer (claude-202612101042-reviewer-sup8f7d95) APPROVED el candidate de CRM-SIM-3-AJUSTES (release c6551f3, arbol 199e230 == reviewed_tree): publish run success, digests ACTIVE con scan 0 HIGH/CRITICAL, bundle reconstruido con sha256 e31d9bf7... identico, S3/AV coinciden, LKG sano con AV y digests en ECR, plan version-only. AC-1 y AC-3 quedan para la aceptacion humana. Evidencia: `evidence/CRM-SIM-3-AJUSTES/reviewer/candidate_review-01.json`.

## Bloqueos
- Ninguno.
