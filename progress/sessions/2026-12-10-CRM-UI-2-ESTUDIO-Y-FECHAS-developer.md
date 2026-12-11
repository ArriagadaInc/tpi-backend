# Sesion archivada: CRM-UI-2-ESTUDIO-Y-FECHAS-developer

- Archivada: 2026-12-10T12:35:48Z
- Estado: DEVELOPING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: DEVELOPING (rol: developer)
- Tarea: CRM-UI-2-ESTUDIO-Y-FECHAS
- Proximo paso: Developer: implementar, correr gates, abrir/actualizar PR, registrar evidencia y submit_for_review
- Ultima transicion: start_development (NEW -> DEVELOPING)
- Actualizado: 2026-12-10T11:34:49Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-10-CRM-SIM-3-AJUSTES-closure.md

## Estado reciente
- DECISION: Deployer (claude-202612101059-deployer-sup8e8771) ejecuto el cutover version-only de CRM-SIM-3-AJUSTES a `h3-crm-sim-3-ajustes-c6551f3-domainlocked-r1` (1 intento, sin option-settings): update completado 11:01:33Z, environment Ready/Green/Ok con la VersionLabel exacta; AV SourceBundle y S3 checksum coinciden con el candidate. Smoke, conteos de logs y AC-1/AC-3 humanos quedan para VERIFYING. Evidencia: `evidence/CRM-SIM-3-AJUSTES/deployment/deployment-01.json`.
- DECISION: Deployer (claude-202612101059-deployer-sup8e8771) verifico CRM-SIM-3-AJUSTES en VERIFYING: smoke sin credenciales 8/8 PASS (CSS servido con `.table-wrap` position: relative), conteos de logs 0 en los 8 patrones y 0 Traceback, cadena de identidad completa. Evidencia: `evidence/CRM-SIM-3-AJUSTES/deployment/verification-01.json`.
- DECISION: Deployer (claude-202612101110-deployer-supc1f35f) registro la verificacion final de CRM-SIM-3-AJUSTES: environment reconfirmado Ready/Green/Ok con la VersionLabel aprobada, AC-1 y AC-3 aceptados por el humano (`acceptance-01.json`; notas: PDF de 6 filas con tasas distintas usa 2 paginas; ficha del lead mide 377 px por las notas, ajeno a este cambio). Evidencia: `evidence/CRM-SIM-3-AJUSTES/deployment/verification-02.json`.
- 2026-12-10: Tarea CRM-SIM-3-AJUSTES cerrada; resumen en tasks/completed/CRM-SIM-3-AJUSTES.yaml
- INSTRUCCION para Developer y Reviewer (ORQUESTADOR INTERACTIVO, CRM-UI-2): medi en AWS DEV con el app.css exacto del commit 4722791 y **AC-3, AC-4 y AC-5 NO se cumplen** (AC-1 y AC-2 si). Las pruebas de texto sobre el CSS no detectan esto.
  - AC-3: a 1280/1440/1920 cada columna de `.sim-grid-4` mide 163px y «Meses de aumento temporal» 178px: con nowrap invade «% aumento temporal». A 375px «Años período diferido» usa 2 lineas y «Meses garantizados» 1: sus casillas quedan a 20px de distancia (`.sim-page .wizard-field { align-content: start }`). Sugerencia: 2 columnas en todos los anchos, sin nowrap, y casillas alineadas por abajo.
  - AC-4: a 1280-1920 `.estudio-table` necesita 666px y `aside.sim-result` le da 346px: sigue el desplazamiento horizontal (`min-width: 0` no encoge el contenido). Sugerencia: sacar `section.estudio-list` del aside a todo el ancho de `.sim-layout` (`grid-column: 1 / -1`).
  - AC-5: a 1280-1920 «Simular» y «Agregar al estudio de pensión» siguen apilados (`.sim-submit-bar` es una sola fila y `.sim-submit-actions` permite wrap). Sugerencia: permitir wrap en la barra para que las acciones bajen juntas a su propia linea, sin wrap entre ellas desde 1024px.
  - El Developer debe corregirlo antes de `submit_for_review`; si la tarea ya esta en revision, son hallazgos mayores (criterios incumplidos).
  - Menor: `app/notifications/sns.py` ahora omite la hora en «Fecha:» (antes la traia). El pedido era solo el formato: usar dd/mm/aaaa HH:MM como el resto del CRM.
- SEGUNDA MEDICION (ORQUESTADOR INTERACTIVO, commit 943e613): AC-3, AC-4, AC-5 y la hora del correo quedan corregidos (verificado en AWS DEV con el CSS exacto). Queda un detalle de coherencia de diseno, que es el pedido central del humano: `section.estudio-list`, ya fuera del aside, no tiene tarjeta (queda suelta sobre el fondo, solo con linea superior). Darle la misma tarjeta que las demas secciones (clase `sim-card`; probado en DEV, se ve bien) y dejar «Limpiar estudio» con su ancho natural (`justify-self: start`; con `sim-card` se estira a todo el ancho).
- DECISION: Developer (other-202612101133-developer-sup15c06a) entrego CRM-UI-2-ESTUDIO-Y-FECHAS en el SHA 75555bd72e2a (PR #179, CI verde): corregio AC-3 (2 columnas alineadas abajo), AC-4 (tabla del estudio como tarjeta a todo el ancho) y AC-5 (barra de acciones con wrap y botones sin apilar desde 1024px) segun las dos mediciones del orquestador, y la «Fecha» del correo ahora incluye la hora (dd/mm/aaaa HH:MM). Evidencia: `evidence/CRM-UI-2-ESTUDIO-Y-FECHAS/developer/developer-03.json`. AC-1..AC-5 y AC-8 quedan `pending_verification` para el smoke visual humano; AC-6, AC-7 y AC-9 con prueba automatica.

## Bloqueos
- Ninguno.
