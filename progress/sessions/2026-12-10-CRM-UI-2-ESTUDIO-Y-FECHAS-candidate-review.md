# Sesion archivada: CRM-UI-2-ESTUDIO-Y-FECHAS-candidate-review

- Archivada: 2026-12-10T13:03:55Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-UI-2-ESTUDIO-Y-FECHAS
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-10T12:59:42Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-10-CRM-UI-2-ESTUDIO-Y-FECHAS-preparing-deployment.md

## Estado reciente
  - Menor: `app/notifications/sns.py` ahora omite la hora en «Fecha:» (antes la traia). El pedido era solo el formato: usar dd/mm/aaaa HH:MM como el resto del CRM.
- SEGUNDA MEDICION (ORQUESTADOR INTERACTIVO, commit 943e613): AC-3, AC-4, AC-5 y la hora del correo quedan corregidos (verificado en AWS DEV con el CSS exacto). Queda un detalle de coherencia de diseno, que es el pedido central del humano: `section.estudio-list`, ya fuera del aside, no tiene tarjeta (queda suelta sobre el fondo, solo con linea superior). Darle la misma tarjeta que las demas secciones (clase `sim-card`; probado en DEV, se ve bien) y dejar «Limpiar estudio» con su ancho natural (`justify-self: start`; con `sim-card` se estira a todo el ancho).
- DECISION: Developer (other-202612101133-developer-sup15c06a) entrego CRM-UI-2-ESTUDIO-Y-FECHAS en el SHA 75555bd72e2a (PR #179, CI verde): corregio AC-3 (2 columnas alineadas abajo), AC-4 (tabla del estudio como tarjeta a todo el ancho) y AC-5 (barra de acciones con wrap y botones sin apilar desde 1024px) segun las dos mediciones del orquestador, y la «Fecha» del correo ahora incluye la hora (dd/mm/aaaa HH:MM). Evidencia: `evidence/CRM-UI-2-ESTUDIO-Y-FECHAS/developer/developer-03.json`. AC-1..AC-5 y AC-8 quedan `pending_verification` para el smoke visual humano; AC-6, AC-7 y AC-9 con prueba automatica.
- DECISION: Reviewer (claude-202612101236-reviewer-supf4f8c9) APRUEBA CRM-UI-2-ESTUDIO-Y-FECHAS en 75555bd72e2a (PR #179, CI run 48545724274 verde, base 7cc1270, merge CLEAN). Sin hallazgos blocker/major; 2 info (pruebas CSS por contenido; confirmacion visual AC-1..AC-5 y AC-8 queda para la aceptacion humana). Evidencia: `evidence/CRM-UI-2-ESTUDIO-Y-FECHAS/reviewer/review-01.json`.
- DECISION: Deployer (claude-202612101253-deployer-sup85c8bd) preparo el candidate de CRM-UI-2-ESTUDIO-Y-FECHAS: release 8d5c8a165a38 (squash PR #179, arbol == reviewed_tree), publish run 48548429436 verde, scan HIGH/CRITICAL = 0, bundle domain-locked sha256 d8e036e3... reproducible, S3 content-addressed y AV `h3-crm-ui-2-estudio-y-fechas-8d5c8a1-domainlocked-r1` (UNPROCESSED). LKG observado: `h3-crm-sim-3-ajustes-c6551f3-domainlocked-r1` (digests presentes en ECR). Evidencia: `evidence/CRM-UI-2-ESTUDIO-Y-FECHAS/deployment/candidate-01.json`.

- DECISION: Reviewer (claude-202612101259-reviewer-sup63fcf6) APRUEBA el release candidate de CRM-UI-2-ESTUDIO-Y-FECHAS (release 8d5c8a165a38, arbol 49a00c17 = revisado). Publish run, digests, scans HIGH/CRITICAL = 0, bundle reproducido (sha256 d8e036e3), S3, AV y LKG verificados; plan version-only. Evidencia: `evidence/CRM-UI-2-ESTUDIO-Y-FECHAS/reviewer/candidate_review-01.json`.

## Bloqueos
- Ninguno.
