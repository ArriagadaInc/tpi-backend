# Sesion archivada: CRM-UI-5-AJUSTES-candidate-review-2

- Archivada: 2026-12-13T17:40:05Z
- Estado: CANDIDATE_REVIEW

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: CANDIDATE_REVIEW (rol: reviewer)
- Tarea: CRM-UI-5-AJUSTES
- Proximo paso: Reviewer: verificar cadena de identidad, scans, bundle reproducible, LKG; candidate_approve o candidate_reject
- Ultima transicion: candidate_ready (PREPARING_DEPLOYMENT -> CANDIDATE_REVIEW)
- Actualizado: 2026-12-13T17:36:52Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-13-CRM-UI-5-AJUSTES-deployer-candidate-2.md

## Estado reciente
- DECISION (DEVELOPING, CRM-UI-5-AJUSTES, retrabajo sesion other-202612131624-developer-sup5b1347): corregidos F-2 a F-4. F-2: `syncCardMoveMenu` solo reofrece el estado de origen si su columna tiene `data-can-drop`. F-3: el tablero marca las tarjetas con reunion vigente (`data-tiene-reunion-vigente`, lectura batch fail-soft de `tpi.citas` via `AgendaRepository.get_lead_ids_with_agendada_cita`) y `board.js` avisa por que y que hacer en lugar de navegar; cuando si se puede agendar, la ficha abre el formulario a la vista (ancla `#agendar-form`). F-4: `setColumnMoreOffset` recalcula el offset de «Ver mas» con el numero real de tarjetas visibles. Commit dcbbf97 en rama `harness/CRM-UI-5-AJUSTES-retrabajo`, PR #194 con CI verde (6 jobs). Evidencia: evidence/CRM-UI-5-AJUSTES/developer/developer-02.json.
- OBSERVACION (ORQUESTADOR INTERACTIVO, 2026-12-13, CRM-UI-5-AJUSTES, sobre dcbbf97) para el Reviewer: el arreglo de F-4 («Ver mas») no tiene efecto en el navegador. `setColumnMoreOffset` solo cambia el atributo `hx-get`, y htmx 1.9.12 (el de `base.html`) fija la URL al procesar el nodo. Lo comprobe en el navegador con un boton de prueba y la peticion cancelada: tras `setAttribute` htmx sigue pidiendo `offset=10`; solo despues de `htmx.process(boton)` pide `offset=3`. Es el criterio AC-1 y el motivo del rechazo humano («no saltar tarjetas en Ver mas»). Correccion posible: llamar `htmx.process(more)` tras cambiar el atributo, con una prueba que lo exija. Verificalo tu y decide. SI vuelves como Developer: parte de tu rama `harness/CRM-UI-5-AJUSTES-retrabajo` y aplica esa correccion.
- DECISION: review CRM-UI-5-AJUSTES (sesion claude-202612131705-reviewer-sup01af6c): REJECTED sobre dcbbf97 (arbol ec9e266), CI 49136997837 verde, 59 pruebas PASS. Hallazgo major: `setColumnMoreOffset` cambia `hx-get` con `setAttribute` sin `htmx.process`; htmx 1.9.12 fija la ruta al procesar el nodo, asi que «Ver mas» sigue pidiendo el offset viejo (AC-1). Verificado por codigo y por la observacion del orquestador. Correccion: `htmx.process(more)` tras cambiar el atributo, con prueba que lo exija. F-2/F-3 (menu, aviso de reunion vigente, ancla) correctos. Nota: `evidence/CRM-UI-5-AJUSTES/reviewer/review-03.json` quedo escrito por error como APPROVED y NO vale; la decision vigente es `review-04.json` (REJECTED).
- DECISION (DEVELOPING, CRM-UI-5-AJUSTES, retrabajo sesion other-202612131708-developer-supbfa14a): corregido F-1. `setColumnMoreOffset` ahora llama `htmx.process(more)` tras actualizar `hx-get` (con guarda si htmx no esta disponible), de modo que htmx 1.9.12 use el offset recalculado y «Ver mas» no salte ni repita tarjetas. Prueba nueva `test_board_js_set_column_more_offset_reprocesa_htmx` que exige esa llamada. Commit dc49d63 sobre la rama `harness/CRM-UI-5-AJUSTES-retrabajo` (sin reescribir historia publicada), PR #194 actualizado, CI verde (6 jobs). Evidencia: evidence/CRM-UI-5-AJUSTES/developer/developer-03.json.
- DECISION: review CRM-UI-5-AJUSTES (sesion claude-202612131718-reviewer-supb4245e): APPROVED sobre dc49d63 (arbol 2eea937), CI 49138804383 verde (6 jobs), 41 pruebas del tablero PASS, ruff/black limpios. F-1 resuelto: `htmx.process(more)` tras cambiar `hx-get`, con prueba que lo exige. Delta acotado a board.js, una prueba y BITACORA. Smoke visual queda para VERIFYING. Evidencia: evidence/CRM-UI-5-AJUSTES/reviewer/review-05.json.
- DECISION: candidate_review CRM-UI-5-AJUSTES (sesion claude-202612131737-reviewer-supf87142): APPROVED sobre release c3b8f79 (arbol 2eea937 == revisado). Publish run 49140143107 success; digests app 5ad2388a y caddy 562f3bb9 ACTIVE con scan sin hallazgos; bundle reconstruido con sha256 a24fcfb4 identico; S3 checksum y AV coinciden; LKG 575b51b Ready/Green/Ok con digests presentes en ECR; plan version-only con rollback unico al LKG. No se ejecuto dry-run. Evidencia: evidence/CRM-UI-5-AJUSTES/reviewer/candidate_review-02.json.

## Bloqueos
- Ninguno.
