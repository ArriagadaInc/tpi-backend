# Sesion archivada: CRM-UI-2-review

- Archivada: 2026-12-10T12:39:02Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-UI-2-ESTUDIO-Y-FECHAS
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-10T12:36:54Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-10-CRM-UI-2-ESTUDIO-Y-FECHAS-developer.md

## Estado reciente
  - AC-5: a 1280-1920 «Simular» y «Agregar al estudio de pensión» siguen apilados (`.sim-submit-bar` es una sola fila y `.sim-submit-actions` permite wrap). Sugerencia: permitir wrap en la barra para que las acciones bajen juntas a su propia linea, sin wrap entre ellas desde 1024px.
  - El Developer debe corregirlo antes de `submit_for_review`; si la tarea ya esta en revision, son hallazgos mayores (criterios incumplidos).
  - Menor: `app/notifications/sns.py` ahora omite la hora en «Fecha:» (antes la traia). El pedido era solo el formato: usar dd/mm/aaaa HH:MM como el resto del CRM.
- SEGUNDA MEDICION (ORQUESTADOR INTERACTIVO, commit 943e613): AC-3, AC-4, AC-5 y la hora del correo quedan corregidos (verificado en AWS DEV con el CSS exacto). Queda un detalle de coherencia de diseno, que es el pedido central del humano: `section.estudio-list`, ya fuera del aside, no tiene tarjeta (queda suelta sobre el fondo, solo con linea superior). Darle la misma tarjeta que las demas secciones (clase `sim-card`; probado en DEV, se ve bien) y dejar «Limpiar estudio» con su ancho natural (`justify-self: start`; con `sim-card` se estira a todo el ancho).
- DECISION: Developer (other-202612101133-developer-sup15c06a) entrego CRM-UI-2-ESTUDIO-Y-FECHAS en el SHA 75555bd72e2a (PR #179, CI verde): corregio AC-3 (2 columnas alineadas abajo), AC-4 (tabla del estudio como tarjeta a todo el ancho) y AC-5 (barra de acciones con wrap y botones sin apilar desde 1024px) segun las dos mediciones del orquestador, y la «Fecha» del correo ahora incluye la hora (dd/mm/aaaa HH:MM). Evidencia: `evidence/CRM-UI-2-ESTUDIO-Y-FECHAS/developer/developer-03.json`. AC-1..AC-5 y AC-8 quedan `pending_verification` para el smoke visual humano; AC-6, AC-7 y AC-9 con prueba automatica.
- DECISION: Reviewer (claude-202612101236-reviewer-supf4f8c9) APRUEBA CRM-UI-2-ESTUDIO-Y-FECHAS en 75555bd72e2a (PR #179, CI run 48545724274 verde, base 7cc1270, merge CLEAN). Sin hallazgos blocker/major; 2 info (pruebas CSS por contenido; confirmacion visual AC-1..AC-5 y AC-8 queda para la aceptacion humana). Evidencia: `evidence/CRM-UI-2-ESTUDIO-Y-FECHAS/reviewer/review-01.json`.

## Bloqueos
- Ninguno.
