# Sesion archivada: CRM-USUARIOS-2-MODULO-review

- Archivada: 2026-12-15T20:15:46Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-USUARIOS-2-MODULO
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-15T20:13:23Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-15-CRM-USUARIOS-2-MODULO-developer.md

## Estado reciente
- DECISION: review CRM-USUARIOS-2-MODULO PR 202 (sesion claude-202612152012-reviewer-supe64a3c) REJECTED sobre d611d91 (CI verde). Evidencia vigente: evidence/CRM-USUARIOS-2-MODULO/reviewer/review-02.json (review-01 queda superada). Major: F-1 change_profile permite dejar el CRM sin Socio activo (AC-4); F-2 change_profile reactiva el asesor de un usuario dado de baja (AC-3); F-3 falta la entrada en docs/BITACORA.md; F-6 el subject pasa a UUID y los no Socios pierden sus estudios previos. Minor: F-4 idempotencia/carrera, F-7 sesion no refleja cambio de perfil y consulta sincrona por peticion. Verificado de la observacion del orquestador: puntos 1, 2, 3 y 5 confirmados; 4 sin prueba ni nota.
- OBSERVACION (orquestador interactivo, 2026-12-15 20:20) para el Reviewer de CRM-USUARIOS-2-MODULO, PR 202 head d611d91; revision independiente de lo mas delicado, VERIFICA cada punto contra el codigo y los AC antes de aprobar: (1) CONTINUIDAD DE IDENTIDAD: `app/auth/database.py` fija `subject=str(id_usuario)` (UUID) y antes el subject venia del secreto de usuarios; `tpi.usuarios` no tiene columna subject y la carga no lo conservo. Para los NO Socios lo guardado bajo el subject viejo deja de ser suyo: `estudio_pension_service.py:57` (`creado_por_subject == actor.subject`), `count_sin_lead(actor.subject)` y el listado de estudios sin lead (`estudio_pension_repository.py:74,96`); la auditoria futura tambien usa el UUID. Choca con la restriccion «no cambiar lo que cada perfil ve o hace»; evalua el impacto real y si el Developer lo documento. (2) ULTIMO SOCIO: `UsuarioService.change_profile` no tiene la proteccion de `deactivate` (ni el repositorio): un Socio puede degradarse a si mismo o degradar al unico Socio activo y dejar el CRM sin Socio (AC-4: «ni dejar el CRM sin un Socio activo»); ademas la cuenta de socios activos en `deactivate` se hace fuera de la transaccion (dos Socios que se dan de baja a la vez pasarian ambos). (3) SESION: `_SessionGuardMiddleware` (`app/web/main.py`) solo invalida por baja; un cambio de perfil o un restablecimiento de clave NO afecta la sesion abierta (el rol queda como en el login hasta que expire). (4) RENDIMIENTO: cada peticion autenticada hace una consulta sincrona a la base (`is_deactivated`) dentro de un middleware async; revisa si hay prueba o nota. (5) menor: un usuario inactivo responde `invalid` sin verificar Argon2 (distinto tiempo que un usuario inexistente o clave mala). Verificado bien por el orquestador: 403 real para no Socios y CSRF en todas las acciones de `routes/usuarios.py`; el guard esta registrado antes de SessionMiddleware (orden correcto).
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml
- 2026-12-15: Tarea CRM-SEGURIDAD-1 cerrada; resumen en tasks/completed/CRM-SEGURIDAD-1.yaml
- 2026-12-15: Tarea CRM-USUARIOS-1-MIGRACION cerrada; resumen en tasks/completed/CRM-USUARIOS-1-MIGRACION.yaml

## Bloqueos
- Ninguno.
