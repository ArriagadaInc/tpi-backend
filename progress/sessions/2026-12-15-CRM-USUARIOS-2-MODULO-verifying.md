# Sesion archivada: CRM-USUARIOS-2-MODULO-verifying

- Archivada: 2026-12-15T22:28:57Z
- Estado: VERIFYING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: VERIFYING (rol: deployer)
- Tarea: CRM-USUARIOS-2-MODULO
- Proximo paso: Deployer: observabilidad + smoke; si hay criterios humanos esperar approve.py accept; verified o verify_failed
- Ultima transicion: deploy_succeeded (DEPLOYING -> VERIFYING)
- Actualizado: 2026-12-15T22:10:42Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-15-CRM-USUARIOS-2-MODULO-deploying.md

## Estado reciente
- PRUEBA EN DEV de CRM-USUARIOS-2-MODULO (orquestador interactivo, 2026-12-15, a pedido del humano; usuario de prueba `prueba.runner`, quedo dado de baja): AC-1 a AC-5 funcionan. Hallazgos para una tarea de ajustes: (a) restablecer clave no cierra la sesion abierta y esa sesion fija una clave nueva sin conocer la del Socio; (b) los desplegables «Cambiar perfil»/«Restablecer clave» quedan cortados dentro de la tabla (boton Guardar fuera de vista); (c) no hay enlace a /cambiar-clave; (d) en /usuarios falta el enlace «Dashboard Ejecutivo» del menu; (e) en la confirmacion de baja etiqueta y valor salen pegados; (f) «Nuevo usuario» viene con perfil Socio preseleccionado; (g) en change_profile la regla del ultimo Socio se comprueba fuera de la transaccion. No probado: regla del ultimo Socio en vivo, cambio voluntario de clave y el ingreso de las otras cuentas reales.
- VERIFICACION F-6 y precondiciones (orquestador interactivo, 2026-12-15, salida pegada por el humano antes del gate; repuesta tras compactacion): consulta de continuidad de identidad en DEV = 6 estudios con creador ajeno a tpi.usuarios, subjects `diego-operaciones` (5) y `dev-alvaro-operaciones` (1); por los nombres corresponden a los dos Socios (ceo y cto), que ven, editan y eliminan todos los estudios, asi que no se pierde acceso; ningun estudio de Coordinador o Runner. Migracion 013 y carga de 7 usuarios: aplicadas en DEV el 2026-12-15 (salida del humano, documentada en PR 201). Anotar al cierre en BITACORA y docs/database.
- DECISION: cutover CRM-USUARIOS-2-MODULO (sesion claude-202612152206-deployer-supb31182): preflight PASS, un unico update-environment version-only a h3-crm-usuarios-2-91359c6-domainlocked-r1, Ready/Green/Ok, cadena de identidad verificada, sin rollback. Evidencia: evidence/CRM-USUARIOS-2-MODULO/deployment/deployment-01.json. Transicion deploy_succeeded aplicada (-> VERIFYING).
- DECISION: verificacion tecnica PASS (verification-01.json): smoke 7/7, conteos de logs 0 (incluido Traceback). `verified` denegado por falta de evidencia 'acceptance' (esperado).
- PENDIENTE HUMANO: aceptar en DEV con los tres perfiles (Socio, Coordinador, Runner) y comprobar que cada usuario actual sigue entrando: AC-1 solo el Socio ve y usa Usuarios (403 al resto, CSRF); AC-2 alta por perfil con cartera lista; AC-3 baja y reactivacion (sesion abierta deja de servir); AC-4 conteo de leads y reuniones antes de la baja, sin autobaja ni dejar el CRM sin Socio activo; AC-5 cambio de perfil, restablecer clave, cambio obligatorio al entrar, minimo 10 caracteres. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4,AC-5`. Despues, el Deployer registra la verificacion final y `verified`.
- DECISION: verificacion final CRM-USUARIOS-2-MODULO (sesion claude-202612152227-deployer-supc8190e): acceptance-01 (humano) acepta AC-1..AC-5; AC-6 y AC-7 met por review-03/candidate_review-01. Environment re-observado Ready/Green/Ok con la version aprobada; smoke tecnico de verification-01 sin cambios (7/7, logs 0). Evidencia: evidence/CRM-USUARIOS-2-MODULO/deployment/verification-02.json. Hallazgos (a)-(g) de la prueba en DEV quedan como candidatos a tarea de ajustes.
- DECISION: verificacion final CRM-UI-5-AJUSTES (sesion claude-202612131915-deployer-supe63d44): acceptance-01 (humano) acepta AC-1..AC-4; AC-5 met por review-05. Verificacion tecnica de verification-01 sin cambios (smoke 7/7 PASS, logs 0). Evidencia: evidence/CRM-UI-5-AJUSTES/deployment/verification-02.json. Pendiente menor del humano (fuera de alcance): el titulo del formulario de agendar queda tapado por la barra superior; candidato a tarea nueva.
- (historico, resuelto) PENDIENTE HUMANO: aceptar en DEV (leads de prueba; dejar su estado como estaba): AC-1 mover tarjeta conserva desplazamiento, columnas inactivas abiertas y lo cargado con «Ver mas» (incluido el offset tras mover), totales correctos, rechazo devuelve la tarjeta; AC-2 columnas bloqueadas distinguibles sin cursor, no solo por color, en claro y oscuro; AC-3 «Reunion agendada» en lead cerrado o ficha sin formulario avisa por que y que hacer, y si se puede abre el formulario desplegado; AC-4 «Mover a...» no ofrece el estado actual y soltar en la propia columna no hace nada, tambien tras mover. Comando (humano): `python scripts/harness/approve.py accept --decision accept --criteria AC-1,AC-2,AC-3,AC-4`. Despues, el Deployer registra la verificacion final y `verified`.
- 2026-12-13: Tarea CRM-UI-5-AJUSTES cerrada; resumen en tasks/completed/CRM-UI-5-AJUSTES.yaml
- 2026-12-15: Tarea CRM-SEGURIDAD-1 cerrada; resumen en tasks/completed/CRM-SEGURIDAD-1.yaml
- 2026-12-15: Tarea CRM-USUARIOS-1-MIGRACION cerrada; resumen en tasks/completed/CRM-USUARIOS-1-MIGRACION.yaml

## Bloqueos
- Ninguno.
