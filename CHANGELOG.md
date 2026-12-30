# Changelog

Todos los cambios notables en este proyecto serán documentados en este archivo.

El formato está basado en [Keep a Changelog](https://keepachangelog.com/) y este proyecto adhiere a [Semantic Versioning](https://semver.org/).

---

## [Unreleased]

### Seguridad
- Excepción temporal de `pip-audit` para `CVE-2026-137940` (Pillow 13.0.0, sin versión corregida publicada; vence el
  2027-01-31) en los workflows de CI y de publicación, vigilada por pruebas. Ver `docs/SEGURIDAD.md`.

> **Recorte del release de CRM-CALIDAD-3 (2026-12-09):** el refactor de
> `CRM-CALIDAD-3-REFACTOR-SIMULADOR` (PR #170) no pudo publicarse con el SHA original
> (`1c12319`) por 3 vulnerabilidades `HIGH` en `sqlite` de la imagen; este release se
> recorta para incluir, junto con la funcionalidad, la imagen corregida del PR #171.

> **Recorte del release de CRM-SIM-2 (2026-12-03):** la calculadora sin lead de
> `CRM-SIM-2-SIN-LEAD` (PR #159) no pudo publicarse con el SHA original por
> vulnerabilidades `HIGH` en las imágenes; este release se recorta para incluir, junto
> con la funcionalidad, las imágenes corregidas del PR #160.

### ✨ Añadido

- **Agendamiento estilo Calendly por duracion, calendario personal de Socios y perfil Cuenta tecnica (CTO)** (CRM-PROD-AJUSTES-B-2)
  - Flujo guiado tipo Calendly en Agendar y Reagendar (AC-1): `app/web/templates/agenda_form_fields.html` se reordena a Responsable -> Duracion -> Fecha y reemplaza el input manual de hora por un campo oculto `name="hora"` alimentado por el panel de disponibilidad (`app/web/static/js/agenda_disponibilidad.js`). Al elegir Responsable + Duracion + Fecha habil, se consulta `GET /agenda/disponibilidad` (sin PII) y se muestran bloques de inicio cada 30 minutos dentro de 09:00..19:00 etiquetados con el rango real de la duracion elegida (30/45/60 min), omitiendo los que excedan las 19:00 y deshabilitando los que se solapen con una cita ocupada; al elegir un bloque libre queda marcado (`slot-seleccionado` + `aria-pressed="true"`) con un resumen legible (fecha, rango, duracion y responsable) y persiste al mover el foco. Cambiar Responsable/Duracion/Fecha recalcula y limpia la hora si deja de ser valida; un sabado/domingo muestra «Solo de lunes a viernes» y enviar sin horario se bloquea con aviso claro. «Reagendar» precarga responsable, duracion, fecha, hora (marcada activa usando `excluir_cita_id`), modalidad, enlace y nota. En movil (360 px) la rejilla usa 2 columnas compactas; `python scripts/ui_css_audit.py` no empeora ninguna metrica (colores sueltos 64, tamanos 13, radios 11, sombras 6, espaciados 65, cortes responsive sin cambios, 0 `!important` y 0 estilos inline nuevos).
  - Calendario personal por defecto para Socios y Coordinadores y «Todos» para Cuenta tecnica (AC-2): `app/auth/simple_dev.py` resuelve `advisor_id` tambien para `ceo` (fail-closed en los roles de cartera) y `app/web/routes/agenda.py` (`_resolve_responsable_filter`/`_resolve_responsable_por_identidad`) abre `/agenda` en el calendario personal del Coordinador (`advisor_id`) y del Socio (`advisor_id` o, si es None, coincidencia exacta normalizada de `display_name` contra responsables `rol="socio"` solo si es unica), mientras la Cuenta tecnica (`cto`) abre siempre «Todos»; se conserva `responsable=todos` o `responsable=<uuid>` al navegar semanas/vistas y el subtitulo personal.
  - Perfil administrable «Cuenta tecnica» (rol `cto`) (AC-3): `app/models/usuario.py` incorpora `cuenta_tecnica` en `BUSINESS_PROFILES`, `PROFILE_TO_ROLE` (`cto`), `ROLE_TO_PROFILE` y `PROFILE_LABELS` («Cuenta técnica», con tilde), con `PROFILE_ASESOR["cuenta_tecnica"] = {"rol": None, ...}`. `app/services/usuario_service.py` crea/cambia a `cuenta_tecnica` sin asesor (`asesor_rol=None`, `link_asesor=False`): al crear se guarda `id_asesor=NULL` sin crear asesor y al cambiar de Socio/Coordinador/Runner se desactiva su asesor previo (`estado_disponibilidad="inactivo"`, `id_asesor=NULL`). `app/web/routes/usuarios.py`, `usuarios.html`, `usuario_ficha.html`, `app/auth/models.py` (`profile_label`) y `base.html` muestran «Cuenta técnica» (no «Socio»); la Cuenta tecnica conserva todos los permisos de superusuario (`is_superuser("cto")`) y no aparece en responsables ni en asignacion de leads, manteniendo la proteccion del ultimo superusuario (ceo/cto) activo.
  - Pruebas, integracion PostgreSQL y documentacion (AC-4): `tests/unit/test_agenda_web.py` (orden y estructura Calendly, franjas por duracion con bloqueo de solapamientos, seleccion persistente, fin de semana, precarga de Reagendar; default de `/agenda` para Socio por `advisor_id` y por `display_name`, Coordinador y Cuenta tecnica), `tests/unit/test_usuarios_domain.py`/`test_usuarios_service.py`/`test_usuarios_repository.py`/`test_usuarios_web.py` (alta y cambio a Cuenta tecnica: `rol cto`, `id_asesor=NULL`, asesor previo inactivo, ausente de responsables, etiqueta «Cuenta técnica»), `tests/unit/test_simple_dev_auth.py`/`test_h3_3_5_advisor_auth.py` (advisor_id para ceo) y `tests/integration/test_usuarios_cuenta_tecnica.py` (PostgreSQL). `CHANGELOG.md` actualizado. Clase A: solo codigo, sin migraciones SQL, sin tocar `deployment/**`, `Dockerfile`, `docker-compose*.yml`, `.github/**`, `requirements/**` ni `pyproject.toml`.

- **Calendarios personales por Socio y Coordinador y disponibilidad al agendar para Runners** (CRM-PROD-AJUSTES-B-1)
  - Calendario personal por defecto en `GET /agenda` (AC-1): cuando un Socio (`ceo`/`cto`) o un Coordinador (`coordinator`) entra a `/agenda` sin el parametro `responsable`, el servidor resuelve su propio `advisor_id` (si figura entre los responsables activos de `agenda.list_responsables()`; sin `advisor_id` activo hace fallback seguro a «Todos») y muestra por defecto su calendario personal (semana y lista de proximas citas filtradas a ese responsable). Se conservan los chips/selector para cambiar a cualquier otro Socio, otro Coordinador o «Todos» (`responsable=todos` explicito, preservado al cambiar de semana o entre Semana/Lista). Los Runners (`advisor`) siguen abriendo `/agenda` con el selector disponible y viendo «De otra cartera» (sin PII) para leads ajenos. El subtitulo de `/agenda` refleja la vista actual en lenguaje de negocio (`_agenda_subline`).
  - Agendamiento con Socios y Coordinadores sin reasignar el lead y acceso del Coordinador responsable de la cita (AC-2): `AgendaService.get_responsables_para_agendar()` y `AgendaService._resolve_responsable()` permiten elegir como responsable de una reunion a cualquier asesor activo con `atiende_reuniones = true` (Socios y Coordinadores), eliminando la restriccion previa que limitaba al Runner solo a Socios o al Coordinador solo a su propia cartera. Al agendar/reagendar un lead de un Runner con un Coordinador, el lead NO se reasigna (sigue en la cartera del Runner). El Coordinador que figura como responsable (`id_asesor`) de una cita: (a) ve el nombre y el enlace a `/leads/{id_lead}` en `/agenda` (`AgendaService._lead_visible_to`); (b) abre la ficha `GET /leads/{id_lead}` y el estudio `/leads/{id_lead}/simulador` con PII enmascarada (`SolicitudService.get_solicitud_detalle_masked` + `SolicitudRepository.lead_active_cita_responsable`, que solo cuenta la cita en estado `agendada`; sin cartera ni cita sigue siendo fail-closed 404); y (c) puede marcar Realizada o No asistio y reagendar/cancelar esa cita sin fallar por `_lead_owned`/`advisor_scope` (`AgendaRepository._cita_actionable` y `_status_scope`), actualizando el estado del lead y la auditoria en la misma transaccion. Nota de alcance: al volver visible la ficha para el Coordinador responsable de una cita `agendada`, este hereda tambien, mientras la cita este `agendada`, la vista/descarga de adjuntos del lead (`SolicitudService.get_attachment` comparte la misma regla de visibilidad) y las acciones POST del simulador del lead, siempre con PII enmascarada (mismo criterio que el resto de perfiles con PII enmascarada); no se amplia el acceso a leads donde no sea dueno de cartera ni responsable de cita.
  - Vista de disponibilidad dentro del formulario de Agendar/Reagendar (AC-3): nuevo endpoint autenticado `GET /agenda/disponibilidad?responsable_id=<uuid>&fecha=<YYYY-MM-DD>` (con `excluir_cita_id=<uuid>` opcional al reagendar), protegido server-side para usuarios con `AgendaService.can_agendar(user)` (anonimo redirige a `/login`; roles sin permiso de agendar reciben 403) y que devuelve unicamente las franjas horarias ocupadas (`inicio`/`fin`) por citas en estado `agendada` de ese responsable en ese dia, sin ningun dato del lead ni del cliente. En `app/web/templates/agenda_form_fields.html` y `app/web/static/js/agenda_disponibilidad.js` (cargado con `defer` y `versioned_static`, sin scripts ni estilos inline), al elegir Responsable y Fecha se consulta y muestra en vivo un panel compacto con los bloques ocupados/libres (clic en un horario libre lo copia al campo de hora). Reutiliza solo tokens de `app.css` (cero `style=""`, cero `!important`, tema claro y oscuro, 360 px sin scroll horizontal); `python scripts/ui_css_audit.py` no empeora ninguna metrica respecto a la linea base (colores sueltos 64, tamanos 13, radios 11, sombras 6, espaciados 65, cortes responsive sin cambios, 0 `!important` nuevos, 0 estilos inline nuevos).
  - Pruebas, integracion PostgreSQL y documentacion (AC-4): `tests/unit/test_agenda_web.py` (calendario personal por defecto para Socio y Coordinador, cambio explicito a otro responsable y a Todos, Coordinador responsable abriendo ficha con PII enmascarada, marcando realizada y viendo el nombre en agenda, aislamiento 404 para otro Coordinador sin cita, disponibilidad con RBAC/parametros/cero PII y exclusion al reagendar) y `tests/unit/test_agenda_service.py` (Runner eligiendo Socio o Coordinador, responsable de cita actuando sin ser dueno y `get_disponibilidad` solo horas). `tests/integration/test_agenda_repository.py` (PostgreSQL) cubre `list_ocupados` (solo horas, sin PII, con `excluir_cita_id`), `lead_active_cita_responsable`, el no-reasignado del lead al agendar con un responsable distinto y el Coordinador responsable que marca realizada/no asistio y reagenda/cancela sin ser dueno, mientras un Coordinador no responsable ni dueno sigue recibiendo 404. `CHANGELOG.md` y `docs/BITACORA.md` actualizados. Clase A: solo codigo, sin migraciones SQL, sin tocar `deployment/**`, `Dockerfile`, `docker-compose*.yml`, `.github/**`, `requirements/**` ni `pyproject.toml`.

- **Dashboard Ejecutivo sin aviso de corte de la migracion 008 y creacion de lead referido desde el Estudio de pension** (CRM-PROD-AJUSTES-A-1)
  - Dashboard Ejecutivo sin jerga tecnica de migracion (AC-1): `app/web/templates/executive_dashboard.html` elimina por completo el banner `coverage-banner` y reemplaza el subtitulo del funnel por lenguaje de negocio («Transiciones registradas en leads con historial completo.»); `app/web/dashboard_presentation.py` reemplaza los mensajes `_FUNNEL_REASONS` de `FUNNEL_SIN_CUTOVER` y `FUNNEL_COBERTURA_PARCIAL` por explicaciones de negocio sin mencionar «migracion 008». `deployment/aws/docker-compose.prod.yml` reenvia `LEAD_STATE_HISTORY_CUTOVER: ${LEAD_STATE_HISTORY_CUTOVER:-}` al servicio `backoffice` (patron `${VAR:-}`, sin valores fijos, solo al backoffice; el `api` no la recibe). Se elimina el CSS `.coverage-banner` y su override de tema oscuro.
  - Boton y modal «Crear lead» en el Estudio de pension sin lead (AC-2): `app/web/templates/simulador.html` muestra, solo con `sin_lead=True`, el boton «Crear lead» y un modal accesible (`role="dialog"`, `aria-modal="true"`) con cabecera fija, cuerpo con scroll interno y acciones visibles, reutilizando los componentes canonicos de `app/web/static/css/app.css` (sin `style=""`, sin `!important`, sin colores ni tamanos sueltos, con tema claro y oscuro). El modal trae los campos de `RegistrarSolicitudRequest` (RUT, nombre, email, telefono, fecha de nacimiento, genero, estado civil, AFP, saldo AFP en pesos, comentarios opcional y los 3 consentimientos), precargado desde el estudio (nombre, sexo, fecha de nacimiento y saldo AFP sugerido `round(saldo_uf * valor_uf)`), con `csrf_token` y el contexto del estudio en curso.
  - Creacion atomica del lead referido y vinculacion del estudio (AC-3): `POST /simulador/crear-lead` (en `app/web/routes/simulador.py`) con autenticacion web, RBAC (`SimuladorService.can_simulate_sin_lead`: Socio y Coordinador; Runner y otros roles reciben 403), CSRF fail-closed y ejecucion en `run_in_threadpool`. `SolicitudService.registrar_lead_referido_desde_estudio` crea en una sola transaccion el lead en estado `nuevo` sin asignacion activa con `origen_lead="referido"` y `fuente_actual="estudio_pension"` (via `SolicitudRepository.marcar_lead_referido`, sin alterar los defaults del alta publica), publica la notificacion de lead creado y, si corresponde, vincula un estudio guardado sin lead dentro del alcance del actor o guarda las simulaciones en curso con `nombre_cliente=NULL` y su evento de auditoria (`estudio_pension_vinculado` / `estudio_pension_guardado`); sin estudio en curso crea el lead limpio. Responde 303 a `/leads/{id_lead}` con flash. Las simulaciones en curso se revalidan reutilizando el flujo «Guardar estudio» (`_parse_sin_lead_cliente_form`, `_parse_simulador_form`, huella de datos fijos y recálculo de filas) antes de guardarlas; si no son válidas, se reabre el modal con 422 y el estudio visible. La vinculación de un `estudio_id` es condicional (`WHERE id_lead IS NULL` + `FOR UPDATE`); si llega `estudio_id`, las simulaciones en curso se ignoran (el estudio guardado es la fuente de verdad).
  - Pruebas y documentacion (AC-4): `tests/unit/test_crear_lead_referido.py` (RBAC, CSRF, 422 con preservacion de datos y estudio visible, 303, origen/fuente, vinculacion y validacion de huella/datos fijos), `tests/integration/test_crear_lead_referido.py` (persistencia del lead referido sin asignacion, vinculacion de estudio guardado, guardado de simulaciones en curso y rollback completo), `tests/unit/test_prod_config_compose.py` (cutover solo al backoffice), actualizaciones en `tests/unit/test_executive_dashboard_presentation.py` y `test_executive_dashboard_render.py` (ausencia de «008» en el HTML del dashboard). `CHANGELOG.md` y `docs/BITACORA.md` actualizados. Clase C: sin migraciones SQL nuevas, sin tocar `docker-compose.yml`, `docker-compose.domainlocked.yml`, `docker-compose.ecr.yml`, `Dockerfile`, `.github/**`, `requirements/**` ni `pyproject.toml`.

- **Configuracion de produccion, certificado CA de RDS, plantilla compose PROD y vista SQL 016** (CRM-PROD-CONFIG-1)
  - Autenticacion de base de datos y sesion fail-closed en produccion (AC-1): `app/config/settings.py` acepta `AUTH_MODE=database` (autenticacion contra `tpi.usuarios` con Argon2id) sin exigir `AUTH_USERS_JSON`, manteniendo compatibilidad total con `simple-dev` en local, testing y aws-dev; en `APP_ENV=production` `validate_auth_configuration()` exige `AUTH_ENABLED=true`, `AUTH_MODE=database` y un `WEB_SESSION_SECRET` de al menos 32 caracteres no vacios (nunca genera un secreto efimero). `app/web/main.py` resuelve el secreto de sesion con `_resolve_session_secret` y `create_web_app()` falla rapido en produccion sin configuracion valida.
  - Bundle CA publico de Amazon RDS us-east-2 para `DATABASE_SSLMODE=verify-full` (AC-2): `deployment/aws/certs/rds-us-east-2-bundle.crt` (extension `.crt`, solo certificados X.509 publicos, sin claves privadas) y el `Dockerfile` lo copia a `/etc/ssl/certs/rds-us-east-2-bundle.crt` con `--chmod=0444`, sin agregar ni modificar paquetes apk.
  - Plantilla de despliegue de Produccion aislada `deployment/aws/docker-compose.prod.yml` (AC-3): topologia de imagen inmutable (api, backoffice y caddy; sin mcp), `APP_ENV=production`, `DATABASE_SSLMODE=verify-full`, `DATABASE_SSLROOTCERT=/etc/ssl/certs/rds-us-east-2-bundle.crt`, pool max 10/15, `DATABASE_STATEMENT_TIMEOUT_MS=10000`, `DATABASE_LOCK_TIMEOUT_MS=3000`, `AUTH_ENABLED=true`, `AUTH_MODE=database`, `WEB_SESSION_SECRET` obligatorio, `WEB_MASK_PII=true`, `DEV_DELETE_ENABLED=false`, `ASSISTANT_ENABLED=false`, `ASSISTANT_DEMO_MCP_ENABLED=false`, `ATTACHMENTS_ENABLED=true` y `ATTACHMENTS_BUCKET`, `TPI_PUBLIC_SITE_URL`, `TPI_ROUTE53_HOSTED_ZONE_ID`, `TPI_PUBLIC_SITE_ADDRESS` y `TPI_BACKOFFICE_SITE_ADDRESS` obligatorios (cero literales de DEV). Sin tocar los demas compose.
  - Migracion 016 (`scripts/sql/016_create_vw_solicitudes_google_sheet.sql` y reversa `016_drop_vw_solicitudes_google_sheet.sql`) (AC-4): versiona de forma idempotente la vista `tpi.vw_solicitudes_google_sheet` reconstruida segun el contrato del AC-4 (no inspeccionada de AWS DEV; equivalencia con DEV pendiente de comparar con `pg_get_viewdef` antes de aplicarla en PROD) (preflight + `CREATE OR REPLACE VIEW`, `LEFT JOIN LATERAL` sobre `tpi.consentimientos`), revoca explicitamente `PUBLIC`, no concede `SELECT` a `tpi_app` ni `tpi_mcp_ro` y revoca el drift a roles distintos del dueno.
  - Documentacion: `docs/database/04_MIGRATIONS.md`, `CHANGELOG.md` y `docs/BITACORA.md` actualizados. Pruebas unitarias de configuracion, bundle CA y compose, y prueba de integracion de la 016. Clase C: sin mutar DEV ni PROD, sin tocar `.github/**`, `requirements/**` ni `pyproject.toml`, y sin archivos `.pem` ni secretos.

- **Script 001 ejecutable y repetible, e indice unico de asesores versionado** (CRM-BD-AMBIENTE-NUEVO-1)
  - `scripts/sql/001_create_tpi_app_role.sql` queda ejecutable y repetible con `psql` y `ON_ERROR_STOP` por un administrador con `CREATEROLE` y sin superusuario (como `tpi_admin` en RDS): el nombre del rol se pasa con `psql -v app_role=<nombre>` (por defecto `tpi_app`) y se resuelve en el servidor con `set_config`/`current_setting` (psql no sustituye `:'app_role'` dentro de un bloque `DO $$`), y `ALTER ROLE` deja de mencionar `NOSUPERUSER` (que solo un superusuario puede fijar, y hacia fallar la segunda ejecucion). Aborta si el rol ya existe y es superusuario; los permisos de base se aplican a la base conectada, no a un nombre fijo.
  - Migracion `015_create_asesores_nombre_unico.sql` (y su reversa `015_drop_asesores_nombre_unico.sql`): crea el indice unico `ux_asesores_nombre` sobre `lower(nombre)` de `tpi.asesores`, repetible e idempotente (no duplica si ya hay un equivalente con otro nombre y aborta si hay nombres repetidos o si `ux_asesores_nombre` tiene otra definicion).
  - `scripts/init_test_database.py` crea el indice como `ux_asesores_nombre`; `docs/database/04_MIGRATIONS.md` y `docs/database/02_PHYSICAL_SCHEMA.md` reflejan la 015 y el nombre del indice.
  - Pruebas: `tests/unit/test_bootstrap_role_migration_scripts.py`, `tests/unit/test_asesores_nombre_unico_migration_scripts.py`, `tests/integration/test_bootstrap_role_migration.py` (psql real como no superusuario, dos corridas) y `tests/integration/test_asesores_nombre_unico_migration.py`. Clase D: solo `scripts/sql/001_*`, `scripts/sql/015_*`, `scripts/init_test_database.py`, `tests/**`, `docs/**` y `CHANGELOG.md`.

- **Asistente TPI: estado actual de la cartera, servidor MCP v4 y respuestas sin datos inventados** (CRM-ASISTENTE-MCP-5-RESUMEN)
  - Servidor MCP v4 (AC-1): en `deployment/aws/docker-compose.domainlocked.yml` la línea `image` del servicio `mcp` pasa al digest `sha256:420855b4860e833996c5da06c7d48ca0152dea82ef5d118de6dd969bf4fc993b` (mismo repositorio `tpi-dev-mcp`, sin etiqueta); no cambia nada más del compose. `deployment/build_eb_ecr_bundle.py` no cambia y el paquete sigue reproducible; `tests/unit/test_domain_locked_bundle.py` actualiza `MCP_IMAGE` y `EXPECTED_BUNDLE_SHA256`.
  - Botón «Estado actual de la cartera» (AC-2): `app/web/templates/asistente_widget.html` agrega, como primer botón sugerido, uno con texto y `data-question` «Estado actual de la cartera», conservando los tres chips anteriores, sin estilos ni scripts en línea.
  - Reglas del resumen ejecutivo en el mensaje de sistema (AC-3): `app/services/assistant/orchestrator.py` agrega al prompt de sistema que, ante «estado actual de la cartera» o «resumen ejecutivo» y existiendo la herramienta `estado_actual_de_la_cartera`, la use; que para ese resumen (y solo para él) no rige el máximo de 2 a 4 líneas (hasta 15 líneas cortas con los casos sin asignar y su espera, el atraso promedio en días sin movimiento y los estancados, los asesores con cartera sin gestión —estancados, sin primer seguimiento, sin notas en 7 días— y las reuniones pendientes sin cerrar); y que nunca complete con ceros ni invente un dato que ninguna herramienta devolvió. Se conservan las reglas actuales (texto plano, solo datos de las herramientas, nombres ocultos, `id_lead` completo) y el modo demo sigue funcionando.
  - Pruebas: nueva prueba del prompt de cartera en `tests/unit/test_assistant_orchestrator.py` y del primer chip en `tests/unit/test_assistant_web.py`. Clase C acotada: en `deployment/**` solo la línea `image` del servicio `mcp`.

- **Asistente TPI: enlaces a la ficha del lead, servidor MCP v3 y fecha de ingreso en la lista** (CRM-ASISTENTE-MCP-4-ENLACES)
  - Servidor MCP v3 (AC-1): en `deployment/aws/docker-compose.domainlocked.yml` la línea `image` del servicio `mcp` pasa al digest `sha256:488e4cd70029b471cebbc5a3a94158ed65308f4a08f7ed613bb6371b36fef8be` (mismo repositorio `tpi-dev-mcp`, sin etiqueta); no cambia nada más del compose. `deployment/build_eb_ecr_bundle.py` no cambia y el paquete sigue reproducible; `tests/unit/test_domain_locked_bundle.py` actualiza `MCP_IMAGE` y `EXPECTED_BUNDLE_SHA256`.
  - Lista con la misma fecha de ingreso que el dashboard y el tablero (AC-2): la columna «Fecha» de `app/web/templates/leads_board.html` muestra `fecha_ingreso` en America/Santiago como `dd/mm/aaaa` (reutilizando `SolicitudService._fecha_ingreso_display`), el orden «Más recientes» (clave `created_at`, por defecto o desconocida) ordena por `l.fecha_ingreso` conservando los desempates actuales, y los filtros «Fecha Desde/Hasta» comparan `l.fecha_ingreso` en lista, tablero, contadores y exportación. En `app/services/xlsx_export.py` la columna «Fecha Ingreso» exporta `fecha_ingreso` (antes `created_at`), con la documentación y el gate de la allowlist actualizados.
  - `lead_ids` en la respuesta del asistente (AC-3): `app/services/assistant/orchestrator.py` recorre en profundidad los resultados JSON de las herramientas ejecutadas y entrega los `id_lead` con forma de UUID (sin repetidos, máximo 500, solo la clave `id_lead`, nunca `id_asesor`/`id_usuario`; resultados no JSON ignorados y respuestas degradadas con lista vacía). El prompt de sistema pide citar el `id_lead` completo y sin abreviar.
  - Enlaces en el widget (AC-4): `app/web/static/js/asistente.js` convierte cada identificador de `lead_ids` (acumulados durante la conversación, también de vueltas anteriores) en un enlace «Ver lead » + primeros 8 caracteres con `href=/leads/<id>`, `target=_blank` y `rel=noopener`, y también enlaza la abreviación de exactamente 8 caracteres (con o sin «...») cuando corresponde a un único id; los mensajes del usuario nunca se enlazan y «Limpiar conversación» olvida los ids. DOM seguro con `createElement`/`textContent` (sin `innerHTML` ni estilos inline); el estilo del enlace va en `app/web/static/css/app.css`.
  - Pruebas: caracterización actualizada en `tests/unit/test_crm_calidad5_caracterizacion.py`, `tests/unit/test_h3_3_6_xlsx_export_builder.py`, `tests/unit/test_h3_3_6_requirements_matrix_gate.py` y `tests/integration/test_crm_lite_board.py` (nueva prueba con `fecha_ingreso` 20/12 23:30 en Chile); orquestador y ruta en `tests/unit/test_assistant_orchestrator.py` y `tests/unit/test_assistant_web.py`. Clase C acotada: en `deployment/**` solo la línea `image` del servicio `mcp`.

- **Asistente TPI: conexión al servidor MCP de la base real (loopback) y modelo DeepSeek vigente** (CRM-ASISTENTE-MCP-3-BD-REAL)
  - Contenedor `mcp` en `deployment/aws/docker-compose.domainlocked.yml` (después de Caddy y antes de `volumes:`): imagen `tpi-dev-mcp` fijada por sha256, `network_mode: "service:backoffice"` (comparte la red del backoffice y escucha solo en loopback, no alcanzable desde Caddy, la API ni Internet), `mem_limit: 300m`, variables `TPI_MCP_*` que toman el token y la base desde propiedades de Elastic Beanstalk (`TPI_MCP_DB_USER=tpi_mcp_ro`, `TPI_MCP_MOSTRAR_NOMBRES="0"`) y healthcheck sobre `http://127.0.0.1:8600/health`. No va en `docker-compose.ecr.yml`.
  - Política ECR de solo lectura: `deployment/iam/tpi-backoffice-dev-ecr-pull.json` suma `arn:aws:ecr:us-east-2:821656895812:repository/tpi-dev-mcp` a la sentencia `PullOnlyTpiDevImages` (el humano ya lo aplicó en AWS con ese contenido). `deployment/build_eb_ecr_bundle.py` no cambia y el paquete sigue siendo reproducible; `tests/unit/test_domain_locked_bundle.py` actualiza `EXPECTED_BUNDLE_SHA256` y agrega la prueba del servicio `mcp`.
  - Modelo por defecto `deepseek-flash` (reemplaza a `deepseek-chat`, dado de baja por DeepSeek el 2026-07-24) en `app/config/settings.py` y en la línea `ASSISTANT_LLM_MODEL` de `deployment/aws/docker-compose.domainlocked.yml` y de `docker-compose.yml`. `app/services/assistant/llm_client.py` agrega `"thinking": {"type": "disabled"}` al cuerpo de la petición (con herramientas, `deepseek-flash` razona por defecto y exigiría devolver `reasoning_content`, que el orquestador descarta con error 400). Pruebas del cliente del modelo en `tests/unit/test_assistant_llm_client.py` y `tests/unit/test_assistant_settings.py` actualizada.
  - Prompt de sistema dinámico en `app/services/assistant/orchestrator.py`: incluye la fecha de hoy en `America/Santiago` con el día de la semana (calculada en cada consulta, para convertir «el jueves» o «el 5 de enero» en fechas), solo afirma que los datos son de demostración cuando `assistant_demo_mcp_enabled` es verdadero, y pide que ante un cliente «(oculto)» no se inventen nombres sino que se cite el `id_lead` y se remita a la ficha. En `app/web/templates/asistente_widget.html` el chip «Estimar pensión» cambia por «Pendientes de hoy» (el servidor real no calcula pensiones). Pruebas de orquestador y de widget actualizadas.
  - Clase C acotada: en `deployment/**` solo se tocan `aws/docker-compose.domainlocked.yml` e `iam/tpi-backoffice-dev-ecr-pull.json`; en `docker-compose.yml` solo la línea del modelo. Sin tocar `Dockerfile`, `docker-compose.ecr.yml`, `.github/**`, `.ebextensions/**`, Caddy, `requirements/**`, `pyproject.toml`, `scripts/sql/**` ni `app/auth/**`. Ningún secreto en repositorio: el token y la clave llegan solo por propiedades de Elastic Beanstalk, que define el humano.

- **Asistente TPI: icono de mayordomo (Variante A), respuestas escuetas en texto plano y pulido visual** (CRM-ASISTENTE-MCP-2-AJUSTES)
  - Respuestas en texto plano estricto: `_SYSTEM_PROMPT` en `app/services/assistant/orchestrator.py` instruye al modelo a responder en español, de forma escueta (máximo 2 a 4 líneas cortas o lista breve con viñetas «• ») y sin Markdown (prohibido `**`, `__`, `*`, `#`, backticks, enlaces y tablas); una función pura y determinista `sanitize_plain_text_reply` en `app/services/assistant/formatting.py` limpia de forma defensiva toda respuesta de `AssistantOrchestrator.ask` (encabezados, negritas/cursivas, backticks, enlaces, filas separadoras `|---|---|`), normaliza listas `- `/`* ` a `• ` y filas de tabla a texto plano legible, y colapsa líneas en blanco preservando montos (`$85.000.000`), UF, porcentajes, fechas, horas y tildes.
  - Icono del mayordomo (Variante A) reemplaza al cerebro en la burbuja, el encabezado y el estado «Pensando...»: silueta sólida exacta (viewBox 32×32, `fill="none"` en el raíz y 4 primitivas con `fill="currentColor"`) en `app/web/templates/asistente_widget.html` y `app/web/static/js/asistente.js`; la clase `.assistant-butler-icon` no aplica `fill: none` ni `stroke`. El indicador «Pensando...» muestra el mayordomo palpitante + halo y texto visible, respetando `prefers-reduced-motion`.
  - Pulido de posicionamiento y lectura: el panel se reordena antes de la burbuja flotante en el DOM (la burbuja queda anclada abajo a la derecha, debajo del panel abierto, sin flotar arriba) y las burbujas de mensaje usan `white-space: pre-line` para respetar saltos de línea y viñetas, manteniendo construcción DOM segura (cero `innerHTML`, cero `style=""`, cero `!important`).
  - Pruebas: `tests/unit/test_assistant_plain_text.py` para el limpiador, casos de orquestador que verifican la sanitización y pruebas de render del widget (SVG del mayordomo, orden panel-antes-de-fab, ausencia del SVG de cerebro anterior, cero `innerHTML`). Auditoría CSS `scripts/ui_css_audit.py --json` antes/después sin métricas que empeoren. Clase A fast-path: solo `app/**`, `tests/**`, `CHANGELOG.md` y `docs/BITACORA.md`, sin tocar `deployment/**`, `Dockerfile`, `pyproject.toml`, `requirements/**`, `scripts/sql/**`, `app/auth/**` ni `.github/**`.

- **Asistente TPI con MCP Client: DeepSeek + burbuja flotante con cerebro palpitante y mini MCP Server de prueba** (CRM-ASISTENTE-MCP-1)
  - Base de asistente inteligente desacoplada y **apagada por defecto** (`ASSISTANT_ENABLED=false`), lista para conectar el futuro MCP Server de RDS PostgreSQL cambiando solo configuración. Configuración centralizada en `app/config/settings.py` con defaults seguros: `assistant_enabled`, `assistant_llm_api_key` (SecretStr, nunca en logs ni HTML), `assistant_llm_base_url`, `assistant_llm_model`, `assistant_mcp_url`, `assistant_mcp_token` (SecretStr), `assistant_demo_mcp_enabled` (forzado a `false` siempre que `APP_ENV=production`), `assistant_allowed_roles` (ceo, cto, coordinator) y timeouts/límites acotados (`assistant_http_timeout_seconds=20`, `assistant_max_tool_rounds=4`, rate limit y `assistant_max_message_chars=1000`). Las URLs salientes solo admiten `https://` externo o `http://` hacia loopback (127.0.0.1/localhost/::1); todo lo demás falla cerrado al arrancar.
  - Cliente MCP Streamable HTTP JSON-RPC 2.0 en `app/services/assistant/` (`initialize` conservando `Mcp-Session-Id`, `notifications/initialized`, `tools/list`, `tools/call`), con respuestas `application/json` y `text/event-stream` (SSE), cabecera `Authorization: Bearer` opcional y contexto de rol `X-TPI-User-Role` para el futuro RBAC del MCP de RDS; cliente DeepSeek compatible con OpenAI Chat Completions (`/chat/completions`) con `tools`/`tool_calls`; y orquestador que descubre herramientas dinámicamente, guía al LLM en español acotado al dominio TPI (honesto, conciso, aclara los datos demo y nunca inventa cifras), limita iteraciones a `assistant_max_tool_rounds` y devuelve `{reply, tools_used, demo_mode}` degradando sin HTTP 500 ni fuga de secretos ante falta de API key, timeout o fallo de red. Solo `urllib3` + stdlib, **sin dependencias nuevas**.
  - Mini MCP Server de prueba en DEV (`POST /internal/mcp-demo`, montado solo con `assistant_demo_mcp_enabled` y nunca en producción) con 4 herramientas sintéticas sin acceso a BD ni PII real: `obtener_fecha_hora_chile`, `calcular_pension_referencial`, `resumen_demo_embudo` y `listar_citas_demo`. Triple defensa en profundidad: (1) `deployment/caddy/Caddyfile` responde 404 a `/internal/*` en el borde; (2) la ruta rechaza 404 cualquier petición con `X-Forwarded-For` o cuyo `client.host` no sea loopback (testclient solo en testing); (3) exige token interno válido (configurado o efímero por proceso).
  - Endpoints web `POST /asistente/preguntar` y `GET /asistente/estado` con RBAC fail-closed del lado del servidor: flag apagado → 404, sin sesión → 401, rol fuera de `assistant_allowed_roles` → 403, CSRF inválido → 403, rate limit por usuario → 429, validación de longitud máxima y recorte seguro del historial; las llamadas bloqueantes a DeepSeek/MCP corren en `await run_in_threadpool` (nunca bloquean el event loop de Uvicorn). Ningún endpoint expone API keys, tokens ni URLs internas.
  - Widget de burbuja flotante con icono SVG de cerebro y panel de chat (~390 px en escritorio, adaptable a 360-375 px sin desborde horizontal), encabezado «Asistente TPI», botones limpiar/cerrar, 3 chips de preguntas sugeridas, burbujas diferenciadas de usuario/asistente, micro-etiquetas discretas «MCP · <herramienta>», compositor de pregunta y estado «pensando» con animación CSS pura de cerebro palpitante + halo concéntrico (respetando `prefers-reduced-motion`). Script estático propio `app/web/static/js/asistente.js` con `defer` y `versioned_static`, CSP `script-src 'self'`, sin scripts inline, sin `style=""`, sin `!important` y construcción DOM segura con `textContent`/`createElement` contra XSS. Solo tokens del sistema de diseño (contraste AA en claro y oscuro).
  - Clase C estrictamente acotada: reenvío de variables `ASSISTANT_*` con defaults seguros (`ASSISTANT_ENABLED:-false`) en `docker-compose.yml` y `deployment/aws/docker-compose.domainlocked.yml` (solo backoffice), y bloqueo `respond 404` para `/internal/*` en `deployment/caddy/Caddyfile`. Sin cambios en BD, sin `pyproject.toml`/`requirements/runtime.lock`, sin `Dockerfile`, `.github/**`, `scripts/sql/**` ni `app/auth/**`.

- **Buscador y ordenamiento de Leads: búsqueda precisa por Nombre o RUT y orden por Edad y RUT numérico** (CRM-LEADS-BUSCADOR-1)
  - El buscador de `/leads` deja de buscar en columnas ruidosas (email, teléfono, estado, AFP, comentarios) y busca **solo por RUT o por Nombre**. Un término con forma de RUT (dígitos, puntos, guiones, espacios y verificador `k`/`K` final) se normaliza (sin puntos, guiones ni espacios) y se busca como **prefijo** contra el RUT normalizado en BD (`LOWER(REPLACE(...))`): `14`, `14.017` o `14.017.892-3` solo encuentran leads cuyo RUT empieza por ese prefijo. Cualquier otro término se divide en tokens y **todos** deben aparecer en `nombre_completo` (AND, en cualquier orden), insensible a mayúsculas y tildes vía `translate()` nativo de PostgreSQL (sin `unaccent`): «Alvaro» encuentra «Álvaro» y «Juan Perez» encuentra «Juan Carlos Pérez».
  - Los comodines `LIKE` (`%`, `_`, `\`) se escapan y la búsqueda queda 100 % parametrizada; aplica igual en `/leads`, `/leads/tablero`, `/leads/tablero/columna` y `/leads/export.xlsx`, siempre con el alcance de cartera (`portfolio_asesor_id`) intacto.
  - El campo muestra la etiqueta «Buscar por nombre o RUT» y el placeholder «Ej: María Rojas o 14.017.892-3»; los filtros actuales (AFP, Estado, fechas, filtros operacionales) y el flujo HTMX/GET siguen intactos.
  - El selector «Ordenar» soporta 4 opciones con dirección: «Más recientes» (`created_at`), «Nombre» (orden case-insensitive), «RUT» (orden **numérico** por el número base del RUT, p. ej. `9.999.999-K` antes que `10.000.000-1`, con desempate por `p.rut`) y «Edad» (nueva, desde `fecha_nacimiento` con dirección semántica: Descendente = mayores primero, Ascendente = menores primero, con `NULLS LAST` en ambos sentidos). `sort_by=edad` se preserva en paginación, tablero y exportación XLSX.
  - Pruebas unitarias dedicadas en `tests/unit/test_crm_buscador_ordenamiento.py`, de rutas web en `tests/unit/test_crm_buscador_web.py` (preservación de `sort_by=edad` en paginación, tablero y exportación XLSX), integración contra PostgreSQL en `tests/integration/test_crm_buscador_ordenamiento.py` (tildes, prefijo RUT sin ruido, comodines literales, orden numérico de RUT y Edad con `NULLS LAST`) y caracterización actualizada en `tests/unit/test_crm_calidad5_caracterizacion.py`. El mapeo de tildes cubre mayúsculas y minúsculas acentuadas (sin depender del `LC_CTYPE` de la BD). Sin migraciones, sin `CREATE EXTENSION`, sin librerías nuevas y sin tocar `scripts/sql/**`, `app/auth/**`, `Dockerfile`, `deployment/**` ni `.github/**`.

- **Ficha del lead: «Recorrido del lead» con los 7 estados del embudo** (CRM-EMBUDO-5-LINEA-TIEMPO)
  - Dentro de la tarjeta de identidad de la ficha (debajo de la identidad, separado por una línea sutil, y encima de Estudios de pensión / Reunión de asesoría) se muestra el bloque «Recorrido del lead»: un stepper 100 % HTML/CSS server-side (sin JavaScript obligatorio) con los 7 estados progresivos canónicos en orden —Nuevo → Asignado → En seguimiento → Reunión agendada → Reunión realizada → En trámite → Cerrado— y, a la derecha del título, el resumen sobrio del tiempo total («X días en proceso», «Cerrado en X días» o «Perdido tras X días»).
  - Cada etapa muestra su estado visual (completada con check en acento teal y línea conectora teal; actual con halo suave y pill de fecha + días transcurridos; futura con nodo hueco y texto atenuado con «—»). Cuando existe el evento de entrada, la etapa muestra su fecha corta (dd/mm, America/Santiago) y la duración en esa etapa («< 1 día» si fue menos de 24 h); las etapas saltadas o sin evento de entrada se muestran honestamente con «—» y los retrocesos o la ausencia de historial no lanzan errores.
  - Variante Perdido: conserva como completadas las etapas progresivas realmente alcanzadas y agrega un nodo de salida en tono danger con la fecha de pérdida y el motivo (si existe), dejando las etapas posteriores tenues. El cálculo normaliza los códigos históricos (`normalize_crm_state_for_display`), usa `fecha_ingreso` (o `created_at` como respaldo) para «Nuevo» y reutiliza los eventos de historial ya cargados para la ficha, sin consultas SQL nuevas.
  - En ≤ 800 px el stepper se adapta a una línea de tiempo vertical compacta (0 px de desborde horizontal). Solo tokens del sistema de diseño en claro y oscuro, sin `style=""` ni `!important`; semántica `ol/li` con `aria-current="step"` y textos de negocio sin PII. Pruebas del cálculo puro y del render web en `tests/unit/test_lead_funnel_timeline*.py`.

- **Dashboard Ejecutivo: «Todo el stock» por defecto, filtros plegables y armonía visual del funnel** (CRM-EMBUDO-4-AJUSTES)
  - «Todo el stock» pasa a ser el período activo por defecto (sin `fecha_desde`/`fecha_hasta`): la etiqueta del período lo indica y la evolución de ingresos, los ingresados, los tiempos y el funnel se calculan sobre todo el stock filtrado, manteniendo el aviso honesto de cobertura parcial cuando hay leads anteriores al corte de la migración 008 (sin inventar tasas). Arriba de los filtros se muestran los 4 rangos rápidos en orden —«Todo el stock», «Último año» (365 días corridos), «Últimos 90 días» y «Últimos 30 días»— marcando el activo y preservando los filtros de dimensión.
  - Los filtros detallados (Desde, Hasta, Granularidad, Estado, Asesor, AFP, Origen del lead, Fuente actual y Aplicar/Limpiar) viven ahora en un `<details>` nativo debajo de los rangos rápidos: plegado en la vista limpia y abierto automáticamente cuando hay un filtro avanzado o un rango de fechas personalizado, con la indicación «Hay filtros activos». URL GET reproducible, sin JavaScript obligatorio.
  - Barras horizontales del funnel visibles y alineadas en todos los anchos: en ≤ 800 px la pista `.funnel-stage .bar-track` ocupa todo el ancho (sin colapsar a 0 px) y en escritorio la columna numérica `.funnel-stage-n` reserva un ancho consistente; la salida Perdido se rellena con el tono danger del sistema de diseño (`--danger`) en claro y oscuro.
  - «Motivos de pérdida» reutiliza el mismo lenguaje visual de barras que «Casos por estado» y «Funnel»: cada motivo muestra etiqueta, barra horizontal proporcional y su conteo/porcentaje; «pidió no ser contactado» conserva el tono danger, el enlace a `/leads?estado_lead=perdido` y la tabla accesible.
  - La etapa «Nuevo» del embudo representa el 100 % de la cohorte: su conteo y el denominador acumulado de las 7 etapas progresivas son el denominador completo (incluidos los leads que pasaron a Perdido), de modo que «Nuevo == denominador» (acum. 100,0 %), el conteo no crece entre etapas, las tasas paso a paso nunca superan el 100 % y «Perdido» comparte la misma cohorte.
  - Todo server-side, sin JavaScript de gráficos, con tokens CSS existentes en claro y oscuro; sin PII. `/dashboard` sigue exclusivo de CEO/CTO (403 fail-closed).

- **Dashboard Ejecutivo: funnel secuencial, motivos de pérdida y casos por estado** (CRM-EMBUDO-4-DASHBOARD)
  - La tarjeta «Funnel y tasas observables» (ámbito `period_activity`) muestra ahora el embudo secuencial de las 7 etapas progresivas en el orden del contrato (`Nuevo → Asignado → En seguimiento → Reunión agendada → Reunión realizada → En trámite → Cerrado`). Cada etapa cuenta los leads cuya etapa progresiva máxima alcanzada es esa etapa o una posterior (códigos legacy colapsados a su estado canónico, sin doble conteo), de modo que el número no crece entre etapas, la tasa paso a paso nunca supera el 100 % y la tasa acumulada desde el ingreso es monótona. «Perdido» se muestra aparte como salida (conteo y porcentaje sobre la cohorte) y las transiciones origen → destino observables quedan en un desplegable `<details>`. Sin período, sin corte de la migración 008 o con cobertura parcial sigue fallando cerrado sin mostrar tasas.
  - Nueva tarjeta «Motivos de pérdida» (ámbito `current_snapshot`, filtros de dimensión, sin fechas): los 6 motivos canónicos con conteo y porcentaje sobre los leads en Perdido, «Sin motivo registrado» solo cuando existen leads perdidos sin motivo, destaque en tono de alerta de «pidió no ser contactado» (no reabrible) y enlace a `/leads` filtrado a Perdido. Sin leads en estado Perdido la tarjeta muestra el estado vacío («Sin leads en estado Perdido») en lugar de seis filas en cero.
  - «Casos por estado» muestra siempre las 8 etapas en el orden del embudo (incluidas las que no tienen leads), suma los códigos legacy a su estado canónico, conserva el enlace de filtro por estado y preserva los estados desconocidos al final. El subtítulo del KPI «Cartera activa» pasa a «Excluye Cerrado y Perdido».
  - Todo server-side, sin JavaScript de gráficos, sin scripts ni estilos inline (CSP intacta), con tokens CSS existentes en claro y oscuro; sin PII. `/dashboard` sigue exclusivo de CEO/CTO (403 fail-closed) y la lectura corre en una única transacción `REPEATABLE READ READ ONLY`.

- **Módulo de usuarios para los Socios** (CRM-USUARIOS-2-MODULO)
  - Nueva pantalla `/usuarios` (solo Socios, `ceo`/`cto`; el resto recibe un 403 real y no ve el enlace) para dar de alta y administrar usuarios Socio, Coordinador y Runner. El alta crea el usuario en `tpi.usuarios` y su asesor de cartera coherente en `tpi.asesores` (`socio` → rol `ceo` con asesor `rol='socio'`; `coordinador` → `coordinator` con `atiende_reuniones=true`; `runner` → `advisor` sin reuniones). Todo con token CSRF.
  - Baja sin borrar (`activo = false` + asesor `inactivo`), con confirmación previa que muestra los leads y reuniones a cargo; no se puede dar de baja a sí mismo ni dejar el CRM sin un Socio activo. La sesión abierta deja de servir en la siguiente petición (guard de sesión).
  - Cambio de perfil y restablecimiento de clave por el Socio; cambio de la propia clave en `/cambiar-clave` (mínimo 10 caracteres). La clave inicial o restablecida obliga a cambiarla antes de seguir usando el CRM.
  - Autenticación contra `tpi.usuarios` con Argon2id (`app/auth/database.py::DatabaseAuthProvider`): se entra solo con usuario y clave, la clave nunca se muestra ni guarda en texto, los usuarios inactivos no entran y, si la base no responde, nadie entra (`unavailable`). Altas, bajas, cambios de perfil y claves quedan en `tpi.auditoria` con autor y fecha.
  - Pruebas por cada regla en `tests/unit/test_usuarios_{domain,service,web,repository}.py`.

- **Mover tarjetas entre estados en el Tablero** (CRM-UI-5-TABLERO-MOVER)
  - En el Tablero de `/leads`, una tarjeta se arrastra a otra columna o se mueve con «Mover a…» (alternativa para teclado y táctil) para cambiar el estado del lead. El movimiento reutiliza el mismo servicio de cambio de estado de la ficha (`SolicitudService.update_lead_status`): mismos permisos, validaciones, token CSRF y auditoría `cambio_estado_lead`, con una ruta nueva `/leads/tablero/{id}/mover` que responde JSON; la ruta de la ficha no cambia.
  - «Asignado» no recibe tarjetas (solo por asignación); el Runner no puede mover a «Reunión realizada», «Ficha generada» ni «Cerrado»; con perfil de solo lectura no hay arrastre ni «Mover a…». El servidor rechaza cualquier intento igualmente.
  - Soltar en «Reunión agendada» no cambia el estado: abre el formulario de agendar de la ficha; el lead pasa a esa columna solo al confirmar. Mover al estado actual no cambia nada ni genera auditoría.
  - JS propio en `/static` con `versioned_static`, sin scripts inline ni librerías; `prefers-reduced-motion` respetado. Pruebas de la ruta por perfil en `tests/unit/test_crm_ui5_tablero_mover_web.py`.

- **Tablero de leads por estado con días en la cartera** (CRM-UI-4-TABLERO-LECTURA)
  - En `/leads`, junto al icono de tema, un icono alterna entre la Lista (la vista vigente) y un Tablero tipo Kanban; la elección se recuerda en el navegador (sin elección se ve la Lista) y el icono solo aparece en `/leads`.
  - El Tablero tiene una columna por estado en el orden del flujo (`Nuevo` → `Perdido`), con el nombre y el total real del estado; los 5 estados inactivos (`Cerrado`, `No interesado`, `Datos erróneos`, `No contactado`, `Perdido`) van plegados al final y se abren con un clic («Sin leads» si no hay).
  - Cada tarjeta muestra nombre, edad, AFP, saldo y fecha de ingreso `dd/mm/aaaa`, abre la ficha del lead con la misma vuelta a la bandeja que la Lista y enmascara los datos personales con la misma regla que la Lista. En una esquina, un número muestra los días calendario en la cartera (hora de Chile, `0` el mismo día, mismo cálculo que el panel ejecutivo) con color por tramos 0-2/3-7/8-15/16-30/+30 solo en estados activos y texto accesible «N días en la cartera».
  - El Tablero respeta los filtros y el orden de la Lista (búsqueda, AFP, estado, fechas, sin asignar, estancado, asesor, origen, fuente) y el alcance de cartera del Runner/Coordinador, todo en el servidor; con filtro de estado solo esa columna trae leads. Cada columna carga 20 tarjetas y «Ver más» trae las 20 siguientes sin recargar la página, con desplazamiento horizontal dentro de su contenedor en claro y oscuro (1280 px y 375 px).
  - Solo lectura: ninguna ruta ni gesto cambia datos; sin librerías nuevas, migraciones ni cambios de autorización, y sin tocar `deployment/`, `Dockerfile` ni `.github/`. JS y CSS propios en `/static` con `versioned_static`, sin scripts inline.

- **Escaneo de secretos en el CI** (CRM-CALIDAD-2-SECRETOS-CI)
  - Los workflows `ci.yml` y `publish-dev-ecr-images.yml` ganan un job `Secret Scan` que corre `detect-secrets`
    (herramienta fijada con versión exacta en `requirements/dev.lock`) sobre los archivos versionados y falla ante
    cualquier hallazgo que no esté en el baseline versionado `.github/secrets.baseline` (solo falsos positivos
    auditados). Sin acciones de terceros ni descarga de binarios; `requirements/runtime.lock` y la imagen Docker no
    cambian. Documentado en `docs/SEGURIDAD.md` y en la Definition of Done.

- **Estudio de pensión con varias simulaciones, guardado e historial** (CRM-SIM-3-ESTUDIO-PENSION)
  - La herramienta pasa a llamarse **Estudio de pensión** en lo que ve el usuario (barra, botón del lead, título y encabezado). Junto a «Simular» aparece «Agregar al estudio de pensión», que acumula hasta 10 simulaciones de renta vitalicia inmediata sobre los mismos datos fijos (sexo y fecha de nacimiento del causante, grupo familiar, saldo y valor UF). La lista del estudio muestra por fila el número, la Opción (I sin aumento temporal, II con aumento), las condiciones y la pensión mensual en UF, con «Eliminar» por fila y «Limpiar estudio».
  - El estudio de trabajo viaja en el formulario (campos ocultos `estudio`, `estudio_huella` y `estudio_id`), sin estado en el servidor. El servidor recalcula todas las filas con el motor y la fecha de hoy (hora de Chile) y valida una huella de los datos fijos para impedir cambiarlos con un estudio en curso.
  - **Descargar estudio de pensión (PDF)**: una sola ficha apaisada con la OPCIÓN I (una fila por simulación sin aumento, «Simple» primero y garantía ascendente) y la OPCIÓN II (una fila por simulación con aumento, columnas del Excel de la oficina), bloques por tasa, y una leyenda con el código de verificación de cada fila en el orden en que se agregaron. Con el estudio vacío se conserva el PDF de una sola simulación. Se corrige el Valor Futuro para calcularse sobre la pensión base (no la aumentada).
  - **Guardar estudio** (botón «Guardar estudio», o «Guardar como copia mía» si el estudio abierto no es editable): escribe en `tpi.estudios_pension` (inserta, actualiza si el usuario es el autor o un Socio, o guarda una copia propia) con topes de 20 estudios por lead y 50 por autor sin lead. La fila y su evento de auditoría van en una sola transacción.
  - **Historial y abrir**: el detalle del lead muestra la tarjeta «Estudios de pensión» (fecha, autor, cantidad de simulaciones, «Abrir» y «Eliminar estudio» con confirmación) y sin lead hay una página «Estudios guardados» (`/simulador/estudios`). Abrir un estudio (`?estudio=<id>`) revalida y recalcula sus filas y precarga los datos fijos.
  - La descarga del PDF de un estudio con N filas registra N eventos append-only (uno por fila) en una sola transacción; guardar/actualizar/eliminar registran eventos `estudio_pension_*` con un detalle sin datos personales. Todo falla cerrado con 404/403/422 y CSRF, y los datos del estudio no van a logs, URL, auditoría, nombre de archivo, sesión ni almacenamiento del navegador.

### ♻️ Refactorizado

- **Partir `generar_pdf` y `_simulador_accion` sin cambiar el comportamiento** (CRM-CALIDAD-3-REFACTOR-SIMULADOR)
  - El generador del PDF se mueve a un módulo propio `app/services/simulador_pdf.py` y `generar_pdf` pasa a ser una función corta que arma la ficha llamando a funciones por sección (banda, fila de datos, Opción I, Opción II, pie, leyenda, estilos comunes y banda inferior). Sigue importable desde `app/services/simulador_service.py`.
  - `_simulador_accion` (ruta del simulador) se parte en pasos con nombre: validar el formulario, calcular, responder con página o con PDF y auditar.
  - Pruebas de caracterización escritas ANTES del refactor (PDF por página/metadatos/páginas y ruta HTTP/auditoría) que fijan el comportamiento y pasan sin cambios. El `BASELINE` de `tests/unit/test_quality_gates.py` se reescribe con claves calificadas por clase (`ruta:Clase.nombre`) y una prueba nueva demuestra que dos métodos homónimos en clases distintas se miden por separado. Sin cambios de comportamiento, sin dependencias nuevas y sin cambios en `app/simulador_pension/**`.

- **Partir `lead_comment_append`, `_resolve_board_data` y `build_timeline_items` sin cambiar el comportamiento** (CRM-CALIDAD-4-REFACTOR-LEADS)
  - `lead_comment_append` (ruta de notas y adjuntos) se parte en pasos con nombre que conservan el orden de los controles de seguridad (sesión, permiso, tamaño de la petición, CSRF, alcance de cartera, límite de tasa y validación del adjunto): respuesta de error común, redirección de éxito, gate de tamaño, parseo del formulario, gate de CSRF, extracción de archivos, nota de solo texto, gate de límite de tasa, validación de adjuntos y nota con archivos. Sin cambios en rutas, mensajes, estados HTTP, auditoría ni permisos.
  - `_resolve_board_data` se parte en parseo de filtros, construcción del query/filtros actuales, URL de paginación y enlazado de `detail_url`; `build_timeline_items` se parte en un constructor por fuente (asignación, cambio de estado, simulación, agenda y nota) manteniendo el orden estable y el desempate por fuente.
  - Pruebas de caracterización escritas ANTES del refactor (`tests/unit/test_crm_calidad4_caracterizacion.py`) que fijan las ramas de la nota, los filtros/orden/paginación del tablero y el orden estable de la línea de tiempo, y pasan sin cambios. Se eliminan el `noqa` de `lead_comment_append` y sus tres entradas del `BASELINE` de `tests/unit/test_quality_gates.py` (que solo baja). Sin cambios de comportamiento, sin dependencias nuevas.

- **Partir `assign_lead`, `_build_crm_query_filters`, `_build_snapshot` y `executive_dashboard` sin cambiar el comportamiento** (CRM-CALIDAD-5-REFACTOR-DATOS)
  - `assign_lead` (asignación de un lead) se parte en la transacción con nombre `_assign_lead_tx` y helpers con nombre (validación del actor y del asesor, detalle de auditoría y fragmentos SQL), conservando el `SELECT ... FOR UPDATE`, el orden de las operaciones y la auditoría escrita en la misma transacción.
  - `_build_crm_query_filters` pasa a componer la cláusula `WHERE` a partir de helpers con nombre (búsqueda, estado, igualdad de columnas, fechas, asesor, alcance de cartera, texto, sin asignar y estancado) y constantes SQL con marcadores `%s`; `_build_snapshot` delega cada sección del snapshot en un helper; y `executive_dashboard` extrae el render de error de filtro, el estado no disponible y el ensamblado del contexto de la plantilla.
  - Pruebas de caracterización escritas ANTES del refactor (`tests/unit/test_crm_calidad5_caracterizacion.py` y `tests/integration/test_crm_calidad5_caracterizacion.py`) que fijan el SQL y los parámetros de los filtros, el snapshot, la respuesta del dashboard y la transacción/concurrencia/auditoría de `assign_lead`, y pasan sin cambios. Se eliminan el `noqa` de `_build_crm_query_filters` y sus cuatro entradas del `BASELINE` de `tests/unit/test_quality_gates.py`. Sin cambios de comportamiento, sin dependencias nuevas y sin tocar `scripts/sql` ni el esquema.

### 🐛 Corregido

- **Ajustes de uso del Tablero al mover tarjetas** (CRM-UI-5-AJUSTES)
  - Mover una tarjeta ya no recarga el tablero completo: se conservan la posición (desplazamiento horizontal y vertical), las columnas inactivas abiertas y lo cargado con «Ver más»; los totales se actualizan en el acto y, si el servidor rechaza, la tarjeta vuelve enseguida a su columna (AC-1).
  - Las columnas que el perfil no puede usar como destino se distinguen a simple vista con un borde discontinuo y una nota visible «No disponible como destino» (candado + texto, no solo por color ni al pasar el cursor), anunciada a lectores de pantalla y con contraste AA (≥ 4,5:1) en claro y oscuro (AC-2).
  - «Reunión agendada» sobre un lead en un estado que no permite agendar (Cerrado, Perdido, No interesado, Datos erróneos, No contactado) avisa por qué y qué hacer en lugar de navegar a una ficha sin formulario; lo mismo cuando el lead ya tiene una reunión vigente (la tarjeta lleva `data-tiene-reunion-vigente`). Si se puede, la ficha se abre con el formulario de agendar desplegado y a la vista (ancla `#agendar-form`) (AC-3).
  - «Mover a…» ya no ofrece el estado que la tarjeta tiene y soltarla en su propia columna no hace nada (ni aviso, ni llamada al servidor, ni navegación), también después de moverla sin recargar (AC-4). Tras mover, el estado de origen solo vuelve al menú si su columna es un destino válido (no se reofrecen estados prohibidos como «Asignado»).
  - «Ver más» recalculó su offset con el número real de tarjetas visibles tras mover sin recargar, de modo que no salta ni repite tarjetas al paginar.
  - Sin cambios en el servicio de estados, permisos, consultas de escritura, auditoría, migraciones ni librerías; sin tocar `deployment/`, `Dockerfile` ni `.github/`. Pruebas en `tests/unit/test_crm_ui5_ajustes_web.py` y `tests/unit/test_crm_ui5_ajustes_css.py`.

- **Desborde en celular y página sobrante del PDF del estudio** (CRM-SIM-3-AJUSTES)
  - La regla base de `.table-wrap` declara `position: relative`: el `.sr-only` (`position: absolute`) de las tablas queda contenido dentro del contenedor con `overflow-x: auto` y a 375 px ya no hay desplazamiento horizontal de página en el estudio (con y sin lead), la tarjeta «Estudios de pensión» ni «Estudios guardados», en claro y oscuro.
  - El PDF de un estudio de 6 filas (3 en Opción I y 3 en Opción II) vuelve a ocupar una sola página: la maquetación del estudio se compacta (interlineado de la leyenda y espaciados/paddings de las tablas) y el pie, la leyenda y la banda del logo se mantienen juntos (`KeepTogether`), de modo que de 1 a 10 filas ninguna página queda solo con la banda del logo. El PDF de una simulación individual no cambia.

- **Rework del estudio de pensión tras la aceptación en AWS DEV** (CRM-SIM-3-ESTUDIO-PENSION, retrabajo de AC-15)
  - «Limpiar estudio» ya no valida la huella de datos fijos: con un saldo, valor UF o grupo familiar cambiado vacía el estudio y conserva lo escrito en el formulario (antes respondía 422).
  - La tasa de venta no es dato fijo: al reabrir un estudio guardado, «Eliminar», «Limpiar», «Guardar» y «Descargar PDF» funcionan con la tasa vacía (botones con `formnovalidate` y el servidor solo exige la tasa para «Simular», «Agregar» y la descarga de una simulación individual).
  - El aviso del navegador al salir se enciende al modificar un estudio guardado (agregar o eliminar una fila) y se apaga al guardar y al abrir un estudio.
  - El encabezado del estudio sin lead enlaza a «Estudios guardados» (`/simulador/estudios`).
  - En pantallas angostas (375 px) las tablas del estudio y de las listas de estudios guardados se desplazan dentro de su contenedor, sin barra horizontal en la página.
  - Un 422 con un estudio en curso muestra sus filas (no una tabla vacía) y el botón de guardar respeta si el autor puede actualizar (no dice «Guardar como copia mía» cuando no corresponde).

- **Build de la imagen de la aplicación: pin de `krb5-libs` desactualizado otra vez** (`Docker Build` del CI en rojo desde 2026-12-19)
  - Alpine 3.24 publicó `krb5-libs 1.22.5-r0` y retiró la `1.22.4-r0`, así que `apk add` dejó de resolverse. El `Dockerfile` fija ahora `krb5-libs=1.22.5-r0`; los otros diez pines siguen vigentes.
  - Se actualizan `EXPECTED_PACKAGES` de `tests/security/test_app_image_supply_chain.py` y el diff esperado del control `Verify runtime Alpine package contracts` del CI.
- **Build de la imagen de la aplicación: pin de `busybox` desactualizado otra vez** (`Docker Build` del CI en rojo desde 2026-12-17)
  - Alpine 3.24 publicó `busybox 1.37.0-r35` y retiró la `1.37.0-r34`, así que `apk add` dejó de resolverse. El `Dockerfile` fija ahora `busybox`, `busybox-binsh` y `ssl_client` en `1.37.0-r35` (misma versión de BusyBox); los otros ocho pines siguen vigentes.
  - Se actualizan `EXPECTED_PACKAGES` de `tests/security/test_app_image_supply_chain.py` y el diff esperado del control `Verify runtime Alpine package contracts` del CI.
- **Build de la imagen de la aplicación: pin de `busybox` desactualizado** (`Docker Build` del CI en rojo desde 2026-12-16)
  - Alpine 3.24 publicó `busybox 1.37.0-r34` y retiró la `1.37.0-r32`, así que `apk add` dejó de resolverse. El `Dockerfile` fija ahora `busybox`, `busybox-binsh` y `ssl_client` en `1.37.0-r34` (misma versión de BusyBox); los otros ocho pines siguen vigentes.
  - Se actualizan `EXPECTED_PACKAGES` de `tests/security/test_app_image_supply_chain.py` y el diff esperado del control `Verify runtime Alpine package contracts` del CI. La imagen de Caddy usa `apk upgrade`, por lo que no cambia.
- **Build de la imagen de la aplicación: pin de `sqlite-libs` desactualizado** (`Docker Build` del CI en rojo desde 2026-12-16)
  - Alpine 3.24 publicó `sqlite-libs 3.54.1-r1` el 2026-12-16 y retiró la `3.54.1-r0`, así que `apk add` dejó de resolverse. El `Dockerfile` fija ahora `3.54.1-r1` (misma versión de SQLite); los otros diez pines siguen vigentes en el índice.
  - Se actualizan `EXPECTED_PACKAGES` de `tests/security/test_app_image_supply_chain.py` y el control `Verify runtime Alpine package contracts` del CI.
- **Build de la imagen de la aplicación: pin de `krb5-libs` desactualizado** (`Docker Build` del CI en rojo desde 2026-12-15)
  - Alpine 3.24 solo publica la versión vigente de cada paquete y `krb5-libs` pasó de `1.22.3-r0` a `1.22.4-r0` el 2026-12-15, así que `apk add krb5-libs=1.22.3-r0` dejó de resolverse y la imagen no se construía. El `Dockerfile` fija ahora `krb5-libs=1.22.4-r0`; los otros diez pines siguen vigentes en el índice.
  - Se actualizan `EXPECTED_PACKAGES` de `tests/security/test_app_image_supply_chain.py` y el diff esperado del control `Verify runtime Alpine package contracts` del CI. La imagen de Caddy usa `apk upgrade`, por lo que no cambia.
- **Imagen de la aplicación con 3 vulnerabilidades `HIGH` en `sqlite`** (publicación a ECR detenida el 2026-12-09, release `1c12319` de `CRM-CALIDAD-3-REFACTOR-SIMULADOR`)
  - El escaneo de ECR informó `CVE-2026-119373`, `CVE-2026-119374` y `CVE-2026-119379` (desbordamientos de memoria en FTS5 y en la extensión de sesiones) en `sqlite-libs 3.53.4-r0`, corregidas desde SQLite 3.54.0. No las causa la aplicación: vienen del paquete de la imagen base de Alpine 3.24. El `Dockerfile` fija `sqlite-libs=3.54.1-r0`, la versión vigente de Alpine 3.24 (el gate de escaneo no se debilitó).
  - Se actualizan `EXPECTED_PACKAGES` de `tests/security/test_app_image_supply_chain.py` y el control `Verify runtime Alpine package contracts` del CI (diff de paquetes frente a la base y `apk info -e sqlite-libs=3.54.1-r0`). La imagen de Caddy no trae `sqlite` y usa `apk upgrade`, por lo que no cambia.
- **Imágenes con vulnerabilidades `HIGH` en paquetes del sistema** (publicación a ECR detenida el 2026-12-03)
  - El escaneo informó 20 hallazgos en la imagen de la aplicación (`openssl`, `krb5`, `musl`, `busybox`) y 2 en la de Caddy (`musl`, `busybox`). El `Dockerfile` fija las versiones corregidas de Alpine 3.24 (`openssl 3.5.10-r0`, `krb5-libs 1.22.3-r0`, `musl 1.2.6-r3`, `busybox 1.37.0-r32`) y el de Caddy actualiza `musl` y `busybox`. Las imágenes base y el código de la aplicación no cambian.
  - Se actualizan `tests/security/test_app_image_supply_chain.py` y el control `Verify runtime Alpine package contracts` del CI, que ahora compara los cambios sin depender del orden e imprime lo que encontró.
- **Build de la imagen de la aplicación: pin de `zlib` desactualizado** (`Docker Build` del CI en rojo desde 2026-11-06)
  - Alpine 3.24 solo publica la versión vigente de cada paquete y `zlib` pasó de `1.3.2-r1` a `1.4-r0`, así que `apk add zlib=1.3.2-r1` dejó de resolverse y la imagen no se construía. El `Dockerfile` fija ahora `zlib=1.4-r0` (`libuuid=2.42.3-r1` sigue vigente). La CVE-2026-85091 afecta a zlib hasta la 1.3.2, por lo que la 1.4-r0 queda fuera del rango afectado.
  - Se actualizan las expectativas del CI (`Verify runtime Alpine package contracts`: diff de paquetes y `apk info -e`) y `EXPECTED_PACKAGES` de `tests/security/test_app_image_supply_chain.py`.
- **Falsos positivos de los indicadores de logs del Harness** (`HARNESS-LOGS-FALSOS-POSITIVOS-CADDY`)
  - Los robots de internet que piden rutas como `/secrets.json` o `/token` dejaban la palabra en el registro de acceso de Caddy y bloqueaban `verified` (indicadores fuertes, que nunca se degradan). En `harness/policies.yaml`, `password`, `cookie`, `secret` y `token` pasan a `"<palabra> -bytes_read"`: `bytes_read` aparece solo en las líneas de acceso de Caddy (validado contra los logs reales de DEV: 1.641 de 1.641, ninguna otra), así que la app y los eventos TLS siguen vigilados. `Authorization -REDACTED`, `Bearer` y `raw_payload` no cambian.
  - Se actualizan la guía del Deployer (`aws-observability`) y las pruebas de `test_log_scan.py`, que fijan los patrones declarados y que los antiguos, sin exclusión, siguen fallando cerrado.
- **Falsos positivos de los indicadores de logs: líneas de acceso de la app** (`HARNESS-LOGS-FALSOS-POSITIVOS-APP`)
  - Tras excluir las líneas de acceso de Caddy, las de uvicorn (la app) también llevan la URL que elige el cliente: los robots piden `/secrets.json`, `/client_secrets.json` o `/.streamlit/secrets.toml` y `secret -bytes_read` dio 8 coincidencias (todas 404) en `CRM-SIM-1-PAGINA-UNICA`, lo que bloqueaba `verified`. Los cuatro patrones fuertes con exclusión pasan a `... -bytes_read -HTTP` en `harness/policies.yaml`; el término `HTTP` de `HTTP/1.1` está en esas líneas de acceso.
  - Se actualizan la guía del Deployer (`aws-observability`) y `test_log_scan.py`, que fijan los patrones declarados y que los anteriores siguen fallando cerrado.
- **Publish de imágenes a ECR fijado en `ubuntu-24.04`** (incidente del release `db51f95`, 2026-10-23)
  - `ubuntu-latest` pasó a `ubuntu-26.04`, donde `docker build` + `docker push` suben a ECR un índice OCI con un manifiesto de atestación. ECR no puede escanear un índice (`UnsupportedImageTypeException`), así que el gate de escaneo vencía sin resultado y el publish fallaba cerrado.
  - `publish-dev-ecr-images.yml` fija todos sus jobs en `ubuntu-24.04`, con una prueba que lo vigila; el runbook documenta el síntoma, la causa y la comprobación del tipo de manifiesto. Para recuperar un publish ya hecho: borrar las dos imagenes del release y relanzar el workflow con el mismo SHA.

### ♻️ Retirado

- **Referencia visual del simulador** (`docs/ui/referencia/simulador/`)
  - La tarea `CRM-SIM-1-PAGINA-UNICA` está cerrada (DONE, aceptada por el humano el 2026-11-18), así que la carpeta con la referencia aprobada (plantilla, hoja de estilos, JavaScript, ruta, pruebas y README) sale de `main`. El diseño vigente está en el código y en `docs/SIMULADOR_USO.md`; el historial de Git conserva la referencia (commit `cddd3be`).
- **Retirada de Streamlit del runtime y Pillow 13** (SEG-DESACOPLAR-STREAMLIT)
  - Se elimina el código legado de Streamlit: `app/streamlit_app.py`, `app/backoffice_app.py`, `app/pages/`, `app/presentation/`, `app/internal_tools/`, `app/components/ui.py`, `app/auth/guards.py` y `app/runtime.py`, junto con las pruebas que solo los ejercitaban.
  - Los helpers que la web y la API sí usaban se movieron sin reescribirlos a módulos sin Streamlit: `get_public_site_url`/`get_public_simulator_url` a `app/components/urls.py`, `format_currency_clp` a `app/components/formatting.py` y `log_health_status` a `app/database/healthcheck.py`.
  - `streamlit` y sus dependencias exclusivas salen de `requirements/runtime.lock`; `pillow` sube a 13.0.0 (era la dependencia que bloqueaba el bump por `pillow<13` de Streamlit). Se declaran explícitamente `uvicorn`, `Jinja2`, `python-multipart` e `itsdangerous`, que antes llegaban de forma transitiva vía Streamlit.
  - El Dockerfile ya no instala ni configura Streamlit (sin `STREAMLIT_*`, sin `COPY .streamlit`) y su `CMD` por defecto arranca la web con uvicorn en `:8501`; el backoffice del `docker-compose.yml` local hace lo mismo (el compose de despliegue ya usaba uvicorn y no cambia).
  - Se elimina el directorio `.streamlit/` (solo contenía `config.toml`, la configuración de Streamlit para host no local); en el PR de la tarea solo se había quitado el `COPY` del Dockerfile.
  - La excepción de `pip-audit` para los 8 avisos de Pillow 12.3.0 queda cerrada: se eliminan los `--ignore-vuln` de `ci.yml` y `publish-dev-ecr-images.yml`, la prueba `tests/security/test_excepcion_pip_audit_pillow.py` y la sección correspondiente de `docs/SEGURIDAD.md` (que ahora deja constancia del cierre). `pip-audit` vuelve a correr sin excepciones.
  - Nuevo test `tests/unit/test_streamlit_retired.py`: importa `app.web.main` y `app.api.main` con el módulo `streamlit` bloqueado y verifica estáticamente que ningún archivo de `app/` lo importa.
  - La API y la web no cambian de comportamiento (rutas, autorización y respuestas idénticas); el historial de git conserva el código retirado.

### ✅ Agregado

- **Reglas de lint de seguridad y complejidad con deuda anotada** (CRM-CALIDAD-1-REGLAS-LINT)
  - `pyproject.toml` suma a `ruff` las reglas de errores comunes (`B`), seguridad (`S`, solo en `app/`) y complejidad (`C901`, `PLR0912`, `PLR0915`) con umbrales fijos: complejidad 15, 60 sentencias y 15 ramas por función. Los `B008` de FastAPI se resuelven por configuración (`extend-immutable-calls` con `Depends`, `Query`, `Header`, `Form`, `File`, `Body` y `Security`); `tests/**`, `scripts/**` y `deployment/**` ignoran `S` y las reglas de complejidad (la `B` queda activa en todo).
  - Hallazgos resueltos sin cambiar el comportamiento: `S110` (los `except Exception: pass` de la limpieza del snapshot ahora registran con `logger.debug`), `S608` (cuatro sitios con `# noqa: S608` justificado: los fragmentos interpolados son constantes o identificadores internos y el input viaja por `%s`, con prueba de un valor hostil que viaja como parámetro), `B905` (`zip(..., strict=True)` en `renta_inmediata.py`), y en pruebas y scripts `B017`, `B905` y `B007`.
  - La deuda de las 4 funciones que superan los umbrales queda anotada con `# noqa` de complejidad y una etiqueta `# CALIDAD:` que nombra la tarea que la paga (`CRM-CALIDAD-3-REFACTOR-SIMULADOR`, `CRM-CALIDAD-4-REFACTOR-LEADS`, `CRM-CALIDAD-5-REFACTOR-DATOS`, o `motor-validado` para el motor matemático validado).
  - Nuevo `tests/unit/test_quality_gates.py`: impide subir los umbrales, anotar deuda de complejidad sin una tarea real y agrandar funciones de más de 80 líneas (baseline que solo baja). Documentación en `docs/ENGINEERING_STANDARDS.md` y `docs/BITACORA.md`.

- **Tabla `tpi.usuarios` para administrar los usuarios del CRM** (CRM-USUARIOS-1-MIGRACION)
  - Migración de clase D `scripts/sql/013_create_usuarios.sql` (y su reversa `013_drop_usuarios.sql`): tabla nueva que guarda los usuarios del backoffice, con `usuario` único sin distinguir mayúsculas (índice `lower(usuario)`), `nombre`, huella Argon2id (`password_hash`, nunca la clave en texto), `rol` con CHECK de los 9 roles que acepta la aplicación, enlace opcional a `tpi.asesores` (sin `CASCADE`), `activo`, `debe_cambiar_clave`, autor y fechas. `tpi_app` recibe `SELECT, INSERT, UPDATE` solo sobre esta tabla (sin `DELETE`: los usuarios se desactivan, no se borran) y, para que los Socios creen y desactiven asesores, `INSERT, UPDATE` sobre `tpi.asesores` (se suman al `SELECT` existente; sigue sin `DELETE`). `PUBLIC` sin privilegios.
  - `scripts/load_usuarios.py` (herramienta del humano, nunca del Harness): lee el secreto `tpi/dev/auth-users`, valida con el mismo parser que la aplicación y carga los usuarios conservando su huella, sin claves en texto, sin imprimir huellas, con simulación por defecto y de forma idempotente.
  - `scripts/init_test_database.py` crea la tabla en su forma final; pruebas de contrato (`tests/unit/test_usuarios_migration_scripts.py`), de la carga (`tests/unit/test_load_usuarios.py`) y de integración (`tests/integration/test_usuarios_migration.py`). Documentación en `docs/database/` (01, 02, 03, 04, 05 y 08).

- **Tabla `tpi.estudios_pension` para guardar estudios de pensión** (CRM-SIM-3-ESTUDIO-MIGRACION)
  - Migración de clase D `scripts/sql/012_create_estudios_pension.sql` (y su reversa `012_drop_estudios_pension.sql`): tabla nueva que guarda un estudio de pensión de forma indefinida, con lead opcional (`id_lead` FK `ON DELETE CASCADE`, la única FK del esquema con `CASCADE`), autor (`creado_por_subject` NOT NULL con CHECK de 1 a 150, `creado_por_nombre` hasta 150 y `actualizado_por_subject`), `nombre_cliente` solo sin lead, `datos_fijos` y `simulaciones` en JSONB con CHECK de forma y tamaño (objeto / arreglo de 1 a 10, hasta 8192 bytes), `version_esquema` y fechas. `tpi_app` recibe `SELECT, INSERT, UPDATE, DELETE` solo sobre esta tabla (primer `DELETE` por diseño: el estudio vive hasta que alguien lo elimina) y `PUBLIC` sin privilegios.
  - `scripts/init_test_database.py` crea la tabla en su forma final para las pruebas de integración de `CRM-SIM-3-ESTUDIO-PENSION`; `scripts/dev_reset_leads.py` conoce la tabla (la inspección la cuenta y el borrado vacía primero los estudios ligados a un lead, sin tocar los estudios sin lead).
  - Pruebas de contrato (`tests/unit/test_estudios_pension_migration_scripts.py`), de integración (`tests/integration/test_estudios_pension_migration.py`) y actualización de `tests/unit/test_dev_reset_leads.py`. Documentación en `docs/database/` (01, 02, 03, 04, 05 y 08).

- **Calculadora de pensión sin lead para Socios y Coordinadores** (CRM-SIM-2-SIN-LEAD)
  - Nueva ruta `GET`/`POST /simulador` que reutiliza la misma página única de `CRM-SIM-1` sin partir de un lead: una tarjeta «Datos del cliente» con nombre opcional (máximo 120 caracteres, solo aparece en la página y en el PDF), sexo (H/M) y fecha de nacimiento obligatorios; el resto del formulario es igual. El motor, las validaciones y la página son exactamente los de la entrada desde un lead (paridad probada: misma pensión, saldo, tasa, renta temporal y código de verificación).
  - Autorización server-side fail-closed: `ceo`/`cto`/`coordinator` reciben 200; `executive` y el resto reciben 403 real; sin sesión, 307 a `/login`; sin CSRF válido, 403. La regla vive en un solo lugar (`app/services/simulador_service.py::SimuladorService.can_simulate_sin_lead`) y la usan la ruta y el enlace «Simulador» de la barra superior (solo visible para esos tres roles, con `aria-current` en la página). El `executive` conserva el simulador desde un lead exactamente como hoy.
  - El PDF efímero se genera igual y registra el evento de auditoría exactamente una vez con `id_lead` NULL, la misma acción/tabla/estructura de `detalle` (sin claves nuevas) y sin el nombre del cliente; si la auditoría falla no se entrega el PDF. Sin nombre, la ficha muestra «Cliente» (sin un tratamiento colgando); con nombre muestra tratamiento y nombre; `<`, `>` y `&` salen como texto en la página y en el PDF. El nombre del archivo no lleva datos personales. Una prueba de integración comprueba el INSERT con `id_lead` NULL y que esa fila no aparece en el historial de simulaciones de ningún lead.
  - Documentación en `docs/SIMULADOR_USO.md` (las dos entradas y quién usa cada una) y esta bitácora. Sin dependencias nuevas, sin cambios en `app/simulador_pension/**`, sin migración ni infraestructura.

- **Eventos de la agenda en el historial del lead y casos por asesor separados en Coordinadores y Runners** (CRM-AGENDA-4-HISTORIAL)
  - El detalle del lead muestra los eventos de la agenda (agendada, reagendada, cancelada, realizada y no asistió) en la línea de tiempo del historial, mezclados con notas, cambios de estado y simulaciones. La lectura usa solo la vista `tpi.v_historial_agenda` (migración 011), unida a `tpi.asesores` por `responsable_id`; la aplicación nunca lee `tpi.auditoria` ni `tpi.citas` para esto. `AgendaRepository.get_lead_agenda_events` + `AgendaService`/`SolicitudService` + `build_timeline_items` (`kind='agenda'`). Cada evento lleva la insignia «Automático», el actor y su texto («Reunión agendada para…», «Reunión reagendada: … → …», etc.); si el responsable no se resuelve se escribe «responsable no disponible». No se muestran ids internos, la nota ni el motivo de cancelación.
  - Alcance y degradación: los eventos se cargan solo cuando el usuario puede abrir el lead (mismo control del detalle); si la vista falla, el detalle responde 200 con el resto del historial, sin líneas de agenda y sin volcar el error.
  - Dashboard ejecutivo: el «Resumen por asesor» y su detalle «Ver casos por estado y asesor» agrupan a los asesores por perfil (Coordinador = `rol='asesor'` + `atiende_reuniones=true`; Runner = `rol='asesor'` + `atiende_reuniones=false`; Socios solo defensivo). Cada grupo tiene su título, su tabla con las mismas columnas y una fila de subtotal que suma solo los conteos (los tiempos promedio muestran «—»); un grupo sin cartera muestra «Sin coordinadores con cartera» / «Sin runners con cartera». «Sin asesor» sigue aparte. El repositorio trae `rol` y `atiende_reuniones` en las mismas consultas (sin consultas nuevas) y el servicio calcula el grupo.
  - Pruebas unitarias y de integración (flujo real de la agenda y agrupación por perfil contra PostgreSQL). Documentación en `docs/AGENDA_USO.md` y `docs/H3_3_4_DASHBOARD_DESIGN.md`.

- **Vista de solo lectura `tpi.v_historial_agenda` para el historial de agenda del lead** (CRM-AGENDA-4-HISTORIAL-MIGRACION)
  - Migración de clase D `scripts/sql/011_create_historial_agenda.sql` (y su reversa idempotente `011_drop_historial_agenda.sql`): vista `tpi.v_historial_agenda` con `security_barrier` sobre `tpi.auditoria` filtrada por las cinco acciones de la agenda (`cita_agendada`, `cita_reagendada`, `cita_cancelada`, `cita_realizada`, `cita_no_asistio`) y `tabla_afectada = 'tpi.citas'`, con columnas `id_auditoria`, `id_lead`, `fecha_hora`, `accion`, `actor_subject`, `id_cita` (UUID), `responsable_id` (UUID, puede ser NULL), `estado_anterior`, `estado_nuevo`, `fecha_hora_anterior` y `fecha_hora_nueva` (TIMESTAMPTZ, pueden ser NULL). Sin `detalle` crudo, `id_persona`, `id_usuario` ni `ip_origen`; la nota y el motivo de cancelación no llegan a la vista.
  - `REVOKE ALL FROM PUBLIC` y `GRANT SELECT` solo a `tpi_app` (sin `SELECT` directo sobre `tpi.auditoria`); sin índice nuevo (reutiliza `auditoria_state_history_idx` de la migración 008). El preflight aborta si `tpi_app` tiene `SELECT`/`UPDATE`/`DELETE` directo sobre `tpi.auditoria` o si falta `USAGE` sobre `tpi`.
  - `scripts/init_test_database.py` crea la misma vista para el bootstrap de pruebas; pruebas de contrato (`tests/unit/test_agenda_historial_migration_scripts.py`) y de integración (`tests/integration/test_agenda_historial_view.py`, con las filas producidas por el flujo real de `AgendaRepository`). Documentación en `docs/database/` y `docs/AGENDA_REUNIONES_DISENO.md`.

- **Agenda de reuniones del CRM** (CRM-AGENDA-2-CALENDARIO)
  - Módulo propio de agenda (`app/models/agenda.py`, `app/repositories/agenda_repository.py`, `app/services/agenda_service.py`) sobre `tpi.citas` (migración 010): agendar, reagendar, cancelar (con motivo) y marcar realizada o no asistió, con responsable de la asesoría y quién agendó. Cada acción cambia el estado del lead reutilizando `update_lead_status` (misma validación y auditoría) y deja un evento `cita_*` en `tpi.auditoria` (`tabla_afectada = 'tpi.citas'`), todo en la misma transacción.
  - Validación server-side del horario (lunes a viernes 09:00–19:00 de Chile, inicio cada 15 minutos, duración 30/45/60, sin agendar en el pasado) y de la modalidad (Google Meet, Llamada, Presencial), con pruebas de los dos cambios de hora de Chile.
  - Responsable validado contra la base: solo filas activas de `tpi.asesores` con `atiende_reuniones`; el Runner solo elige Socios, el Coordinador se elige a sí mismo o a un Socio, y el Socio elige a un Socio o al Coordinador dueño de la cartera del lead; un Coordinador nunca es responsable de leads ajenos. El formulario solo ofrece las opciones válidas.
  - `GET /agenda` con vista de semana (navegación anterior/siguiente/hoy) y de lista, filtro por responsable, para todos los perfiles autenticados. Un lead fuera del alcance aparece sin nombre, sin id y sin enlace en la respuesta del servidor (el Socio ve todo).
  - Tarjeta «Reunión» en el detalle del lead con la reunión agendada (o la última) y las acciones permitidas al perfil; entrada «Agenda» en el menú superior para todos los perfiles. Si la base falla o faltan las columnas de la migración 010, la agenda muestra un aviso y el resto del CRM sigue funcionando.
  - Matriz de permisos rol × acción × alcance (Runner, Coordinador, Socio, roles de solo lectura y roles heredados) probada en el servidor; el Runner recibe un rechazo real al intentar marcar realizada o no asistió.
  - Documentación de uso en `docs/AGENDA_USO.md`; sin dependencias nuevas.

- **Ampliación de `tpi.citas` y `tpi.asesores` para la agenda de reuniones** (CRM-AGENDA-1-MIGRACION)
  - Migración de clase D `scripts/sql/010_extend_citas_agenda.sql` (y su reversa `010_drop_citas_agenda.sql`): `tpi.citas` gana responsable obligatorio (`id_asesor NOT NULL`), `fecha_hora_fin` (CHECK > `fecha_hora`), quién agendó (`agendada_por_subject`/`agendada_por_nombre`), `nota`, `motivo_cancelacion` y `updated_at`; CHECK de `estado_cita` (`agendada`, `realizada`, `no_asistio`, `cancelada`); un índice único parcial (una reunión agendada por lead) y una restricción `EXCLUDE USING gist` (un responsable no se pisa, requiere `btree_gist`); `tpi.asesores` gana `atiende_reuniones`; `tpi_app` recibe `SELECT, INSERT, UPDATE` sobre `tpi.citas` sin `DELETE`.
  - `scripts/init_test_database.py` crea `tpi.citas` en su forma final y `tpi.asesores.atiende_reuniones` para las pruebas de integración de la agenda.
  - `scripts/dev_usuarios.py` gana `socios` (alta idempotente de CEO/CTO como responsables, rol `socio`) y `marcar-coordinadores` (marca a los Coordinadores por `advisor_id`), ambos plan por defecto y con validación de la migración aplicada.
  - Documentación en `docs/database/` (02, 04 y 08) y pruebas de contrato, unitarias e integración.

- **Documentación del inventario de DEV y herramienta de reinicio de datos**
  - `docs/database/08_DEV_DATA_INVENTORY.md`: procedencia de los datos de DEV, inventario con fecha (2026-10-24), orden de dependencias de las claves foráneas, ubicación de los adjuntos en S3, consultas útiles y el procedimiento de reinicio.
  - `docs/database/02_PHYSICAL_SCHEMA.md` y `01_ARCHITECTURE.md`: las cinco tablas operativas del pipeline (`campanas_atribucion`, `eventos_lead`, `citas`, `fichas_diagnosticas`, `ingesta_google_sheets`) y el mapa de relaciones.
  - `scripts/dev_reset_leads.py` (solo para el humano, solo contra DEV por el túnel, con `tpi_admin`): `--inspeccionar` (solo lectura), simulación por defecto y `--ejecutar` con frase de confirmación; borra los leads sintéticos con sus tablas dependientes y los adjuntos de S3 y siembra 100 leads ficticios completos en los 12 estados (50 hombres de 62 a 68 años y 50 mujeres de 57 a 63, con género, estado civil y AFP de los catálogos, consentimiento, atribución de campaña, evento e ingesta). Pruebas en `tests/unit/test_dev_reset_leads.py`.

- **Revisión previa a producción de los adjuntos de notas** (CRM-ADJUNTOS-REVISION-PREPROD)
  - Informe `docs/ADJUNTOS_REVISION_PREPROD.md` con los seis puntos abiertos (archivos incrustados, visibilidad, EXIF/GPS,
    retención y borrado, costo de GuardDuty y streams comprimidos): cómo funciona hoy con referencias al código, riesgo,
    opciones, recomendación propuesta y la pregunta para el humano. No decide nada ni cambia el comportamiento.
  - Script de solo lectura `scripts/adjuntos_revision_preprod.py`: mide el uso real en `tpi.auditoria` con agregados (sin
    PII, sin SHA-256 y sin identificadores) usando la conexión de la aplicación.
  - Pruebas de caracterización que fijan los límites conocidos sin cambiarlos (`tests/unit/test_attachments_known_limitations.py`)
    y pruebas del script (`tests/unit/test_adjuntos_revision_preprod.py`).

- **Ajustes de los adjuntos: rechazos por causa, estados de escaneo y borrado visible** (CRM-ADJUNTOS-3-AJUSTES)
  - Los rechazos de subida ahora dicen el motivo concreto de cada archivo, con su posición («Archivo 2 de 3») y sin repetir su nombre ni su contenido; se validan todos los archivos y se informan todos los fallos juntos, y sigue siendo todo o nada (si falla uno no se sube ninguno). El código `unsafe_pdf` se divide por causa: `pdf_encrypted`, `pdf_javascript`, `pdf_launch` y `pdf_embedded_files`, y cada rechazo se audita con su código específico. Para PDF cifrado o con scripts el mensaje sugiere volver a guardarlo con «Imprimir y Guardar como PDF».
  - Las reglas de PDF respetan dónde termina cada nombre (espacio, delimitador de PDF o fin de datos, tras decodificar los escapes `#xx`): `/JS`, `/JavaScript`, `/Launch` y `/Encrypt` siguen rechazando, pero `/JSON` o `/EmbeddedFiles` ya no se confunden con ellos.
  - Los PDF con archivos incrustados se permiten (decisión del humano, opción B) con condiciones: JavaScript, `/Launch` y los cifrados se siguen rechazando; el dato `archivos_incrustados` queda en la auditoría; la marca `[adjunto:pdfe:<uuid>]` distingue estos PDF y la nota muestra «Contiene archivos incrustados: ábrelo en el navegador»; el ajuste `ATTACHMENTS_ALLOW_PDF_EMBEDDED_FILES` (verdadero por defecto) permite volver al rechazo.
  - El borrado de un adjunto reemplaza su marca en `tpi.leads.comentarios` por `[adjunto-eliminado:<tipo>:<uuid>]` con un UPDATE parametrizado acotado al lead (el objeto de S3 se borra primero; si ese borrado falla, la nota no se toca). La nota muestra «Archivo eliminado» sin imagen ni enlaces, también para los PDF.
  - La página del lead lee la etiqueta `GuardDutyMalwareScanStatus` (solo lectura, `s3:GetObjectTagging`) de los adjuntos de los últimos 30 minutos y muestra «Escaneando», «Bloqueado: se detectó una amenaza», «Bloqueado: no se pudo escanear» o «No disponible»; tope de 20 consultas por página y las notas más antiguas no consultan S3.
  - `GET /leads/{id}/adjuntos/{uuid}` responde con una página HTML sencilla y escapada (404, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`) cuando el objeto no está disponible, idéntica para un lead no visible, un uuid sin marca y un objeto no disponible.

- **Adjuntos en las notas de seguimiento del lead** (CRM-ADJUNTOS-2-CODIGO)
  - El detalle del lead permite adjuntar imágenes (PNG y JPEG) y PDF a una nota de seguimiento: subida multipart en `POST /leads/{id}/comments`, vista en línea y descarga en `GET /leads/{id}/adjuntos/{uuid}` y borrado en `POST /leads/{id}/adjuntos/{uuid}/eliminar` (solo `ceo`/`cto`).
  - Validación por contenido en `app/attachments/validation.py`: el tipo lo decide el contenido (firma PNG/JPEG o `%PDF-`), nunca la extensión ni el `Content-Type` declarado; se leen solo las dimensiones de los encabezados sin decodificar píxeles (tope de 50 millones de píxeles) y se rechazan SVG, HTML, GIF, TIFF, WebP, ejecutables y PDF con `/JS`, `/JavaScript`, `/Launch`, `/EmbeddedFile` o `/Encrypt` (incluidos los escapes `#xx` de los nombres).
  - Almacenamiento privado en S3 detrás de una interfaz inyectable (`app/attachments/storage.py`, patrón de `app/notifications/sns.py`): clave `leads/<id_lead>/<uuid>` generada por el servidor, metadatos con tipo/tamaño/SHA-256/sujeto/fecha (nunca el nombre original) y sin etiquetas de la app; un 403 o un `NoSuchKey` de S3 se tratan igual («adjunto no disponible»).
  - Sin tabla nueva: la relación nota-adjunto es la marca `[adjunto:<tipo>:<uuid>]` en `tpi.leads.comentarios`, agregada solo por el servidor; las marcas se quitan del texto mostrado y de la exportación XLSX, y el texto del usuario que las imite se neutraliza.
  - Cada subida, rechazo, vista, descarga y borrado audita en `tpi.auditoria` (`acciones` `adjunto_subido`, `adjunto_rechazado`, `adjunto_visto`, `adjunto_descargado` y `adjunto_eliminado`; `tabla_afectada` = `tpi.leads`), sin nombres de archivo ni contenido.
  - Configuración fail-closed: `ATTACHMENTS_ENABLED` (falso por defecto), `ATTACHMENTS_BUCKET` (obligatorio si se enciende) y `ATTACHMENTS_S3_REGION`; el compose de despliegue enciende la función solo en el backoffice con valores literales, y localmente queda apagada.

- **Línea de tiempo del lead: simulaciones generadas** (SIM-HISTORIAL-LINEA-TIEMPO)
  - Nueva vista de solo lectura `tpi.v_historial_simulaciones` (migración `009`, `change_class D`) sobre `tpi.auditoria` filtrada por `accion = 'simulacion_renta_vitalicia'`, que expone la evidencia completa de cada simulación (ejecutivo, escenario, versión del modelo, código de verificación, las entradas completas —causante y beneficiarios con sus fechas de nacimiento, invalidez y relación— y el resultado completo), sin censurar ningún dato registrado (decisión del humano, 2026-10-19). `security_barrier`, `REVOKE ALL FROM PUBLIC` y `GRANT SELECT` solo a `tpi_app`; sin `SELECT` directo sobre `tpi.auditoria`. Rollback idempotente en `scripts/sql/009_drop_historial_simulaciones.sql`.
  - El detalle del lead muestra cada simulación en la línea de tiempo (junto a asignaciones, cambios de estado y notas), ordenadas por fecha, con un resumen «Simulación generada» (ejecutivo, escenario, pensión mensual en UF y código) y un detalle desplegable con todas las entradas y el resultado. La aplicación lee **solo** la vista, nunca `tpi.auditoria`.
  - La visibilidad sigue las reglas vigentes del detalle del lead (un `advisor` solo ve leads de su cartera; 404 si no es visible).

- **Tablas de mortalidad del simulador reproducibles desde el repositorio** (`scripts/tablas_mortalidad/`)
  - Se incorporan el Excel de la CMF del que salen las tablas (sin editar, con `procedencia.json`: fuente, norma, fecha, tamaño y `sha256`) y el script que construye `app/simulador_pension/datos/tablas_mortalidad.npz`, con validación de encabezados y modo `--verificar`.
  - El `.npz` que ya usaba el motor se reconstruye idéntico desde el Excel; no cambia ningún valor ni la versión del modelo.
  - Prueba nueva `tests/unit/test_tablas_mortalidad.py`: el CI falla si el Excel, `procedencia.json` y el `.npz` dejan de ser coherentes.
  - Documentado en `docs/SIMULADOR_USO.md` (§8.2) y en `scripts/tablas_mortalidad/README.md`.

- **Documento de uso y mantención del simulador** (`docs/SIMULADOR_USO.md`)
  - Casos soportados y fuera de alcance, rangos de entrada, qué entrega el PDF y la precisión medida.
  - Qué hay que hacer para mantener el simulador vigente: tablas de mortalidad (origen, procedimiento de actualización), constantes empíricas y legales, tasa de venta, ventana de fechas y campaña canaria.
  - Solo documentación: sin cambios de código, base de datos ni despliegue.

- **Simulador: asistente de 3 pasos con la marca de TPI** (SIM-WIZARD-3-PASOS)
  - La pantalla del simulador (`/leads/{id}/simulador`) se rehace como un asistente de 3 pasos: 1 «Datos de la simulación», 2 «Grupo familiar» y 3 «Resultado», con un indicador de pasos conectados por una línea; los pasos completados muestran un lápiz y permiten volver conservando lo ingresado.
  - Paso 1: fecha de simulación de solo lectura (fecha actual de `America/Santiago` calculada en el servidor), tipo de pensión («Vejez edad»), tasa de venta, meses garantizados, años de período diferido, meses y % de aumento temporal, saldo en UF y valor UF opcional, con los rangos validados de la V1. «Continuar» valida este paso en el servidor y muestra los errores en el mismo paso.
  - Paso 2: el causante (el lead) aparece como primera fila sin editarse ni eliminarse; el cónyuge y hasta 4 hijos se agregan, editan y eliminan con un modal (parentesco, tipo de relación con padre/madre solo para hijos, sexo, condición de invalidez, fecha de nacimiento y edad calculada). Se respetan las reglas de la V1 (un cónyuge, máximo 4 hijos, cónyuge inválido rechazado).
  - Paso 3: tarjetas de Monto pensión, Saldo total y Tasa de venta (más Renta temporal y Meses de diferimiento en renta temporal), resumen de la simulación, grupo familiar y el aviso «Valores referenciales, no vinculantes». «Simular» calcula el resultado en pantalla **sin persistir ni auditar**; «Descargar PDF» genera el PDF en memoria y registra el evento de auditoría (como hasta ahora).
  - Marca de TPI: logo oficial (topbar compartido), paleta del CRM y azul marino `#0f243e` de la ficha (paso activo y cabecera del modal). Sin logos, nombres ni el naranja del simulador de referencia; sin librerías ni CDN nuevos (JavaScript propio en `app/web/static/js/simulador_wizard.js`).
  - El motor, la autorización (403 fuera de executive/ceo/cto), la validación, el cálculo y el escape del PDF no cambian. La relación RVD/RT queda oculta en 100 (el asistente replica la estructura del simulador de referencia, que no la expone; el motor y la API siguen aceptando 50/51–99).

- **Simulador de renta vitalicia en el CRM (perfil ejecutivo)** (SIM-RV-V1)
  - Motor puro `app/simulador_pension` que reproduce el simulador de referencia dentro de ±1 UF (435/435 casos del fixture).
  - Panel y formulario en el detalle del lead, visible solo para `executive` y superusuarios `ceo`/`cto` (403 real para el resto).
  - PDF efímero en memoria con escape de marcado, sin RUT, correo ni teléfono del lead.
  - Evento funcional append-only en `tpi.auditoria` sin PII (`app/services/simulador_auditoria.py`).
  - Dependencia nueva: `reportlab==5.0.1`.

- **Evidencia de entradas y resultado del simulador** (SIM-EVIDENCIA-ENTRADAS)
  - El evento append-only de la generación del PDF (`tpi.auditoria.detalle`, acción `simulacion_renta_vitalicia`) pasa a ser un detalle versionado (`schema_version`) que guarda, además de los metadatos funcionales (ejecutivo, escenario, versión del modelo y código de verificación), las entradas de la simulación (causante, saldo, tasa, garantía, aumento, diferimiento, relación RVD/RT, valor UF y beneficiarios: cónyuge e hijos) y el resultado (pensión y, en renta temporal, renta temporal y meses de diferimiento).
  - El detalle es de solo escritura (la aplicación no lo lee), no altera el lead y no contiene nombres, RUT, correo ni teléfono; la retención es indefinida (decisión del humano, 2026-10-19), sin purga ni expiración, y queda pendiente su revisión normativa.
  - Las entradas guardadas bastan para reproducir el resultado y el código de verificación.

### 🔒 Seguridad

- **Endurecimiento pre-producción: event loop no bloqueante, timeouts, idempotencia de notas y colisiones** (CRM-PROD-HARDENING-1)
  - Las rutas POST asíncronas del backoffice (`leads`, `agenda`, `auth`, `usuarios` y `simulador`) ejecutan sus llamadas síncronas a la base, S3, Argon2 y generación de PDF/XLSX fuera del event loop con `starlette.concurrency.run_in_threadpool`, siguiendo el patrón del guard de sesión; una prueba real verifica que un POST de cambio de estado lento no bloquea las respuestas de `GET /login` concurrentes.
  - Timeouts cortos y acotados: el cliente S3 (`connect_timeout=3`, `read_timeout=10`) y el cliente SNS (`connect_timeout=2`, `read_timeout=4`, `retries={"max_attempts": 2}`) se construyen con `botocore.config.Config`; la publicación del aviso de lead creado sale del camino crítico de `POST /api/v1/leads` hacia `FastAPI BackgroundTasks` solo cuando el lead es realmente nuevo.
  - `DatabaseConnectionConfig` incorpora `DATABASE_STATEMENT_TIMEOUT_MS` (por defecto 10000) y `DATABASE_LOCK_TIMEOUT_MS` (por defecto 3000), validados como enteros positivos e inyectados como `options` de libpq en `connection_parameters()` y `pool_signature()`.
  - Idempotencia thread-safe en notas y adjuntos (`POST /leads/{id}/comments`): el formulario envía un `submission_token` único por render y un deduplicador acotado en `app.state` (con `threading.Lock`, TTL y tamaño máximo) evita duplicar la nota o los objetos S3 por doble clic o envíos simultáneos; el token se libera ante una validación o un error para permitir reintento, y su ausencia mantiene compatibilidad total.
  - Detección de colisión optimista en `POST /leads/{id}/status` y el tablero: el formulario envía el `expected_state` que el usuario veía y, dentro de la transacción `SELECT ... FOR UPDATE`, si el estado real ya cambió (y no es el destino pedido) el servidor responde 409 con un mensaje amable en español y el estado real, sin sobrescribir.
  - Etiquetas de ambiente dinámicas: `app.state.web_env_label` se deriva de `normalized_app_env` («Ambiente DEV», «Ambiente Local», «Ambiente Pruebas» o vacío en producción) y el asunto de SNS se deriva de `event.environment` (`[TPI DEV]`, `[TPI LOCAL]`, `[TPI TEST]` o `[TPI]`), eliminando el hardcodeo de DEV.

- **Excepción acotada de `pip-audit` para 8 avisos de `pillow` 12.3.0** (corregidos solo en Pillow 13.0.0; `streamlit` exige `pillow<13`)
  - Ignorados por ID en `ci.yml` y `publish-dev-ecr-images.yml`, con vencimiento 2026-11-20 y condición de salida documentada en `docs/SEGURIDAD.md`. Motivo: la aplicación no recibe archivos de usuarios.
  - Prueba `tests/security/test_excepcion_pip_audit_pillow.py`: el CI falla si los workflows difieren de los 8 IDs, si aparece código que reciba archivos de usuarios, si cambia la versión de Pillow o si vence la fecha.

- **`certifi` 2026.7.22 → 2026.10.19** (`requirements/runtime.lock`): corrige GHSA-6q48-6c7w-9gw2, que `pip-audit` empezó a reportar el 2026-10-20 y hacía fallar el `Security Audit` de cualquier PR. Dependencia transitiva de ejecución; sin cambios de código.

### 🔄 Cambiado

- **Simulador en una sola página, sin «Continuar», con panel de resultado fijo** (CRM-SIM-1-PAGINA-UNICA)
  - El simulador deja de ser un asistente de 3 pasos y pasa a una sola página: a la izquierda el formulario en dos tarjetas («Datos de la simulación» con «Opciones de la renta» plegable, y «Grupo familiar»); a la derecha el panel de resultado, fijo al desplazarse (en celular, debajo del formulario y con desplazamiento automático hasta el resultado).
  - «Simular» ejecuta el proceso: valida y calcula en el servidor, muestra el resultado en el panel conservando lo ingresado y no persiste ni audita. «Descargar PDF» vive en el panel de resultado, aparece solo cuando hay resultado y sigue generando el PDF efímero y registrando el evento append-only de auditoría exactamente una vez.
  - Se eliminan «Continuar» y «Volver», los `intent` `continuar`, `volver_paso1` y `volver_paso2`, la función `_parse_paso1_form` y el parámetro `active_step`; un `intent` desconocido (un formulario viejo abierto durante el despliegue) se trata como `simular`, así nunca genera PDF ni auditoría.
  - «Opciones de la renta» empieza cerrada y se abre sola solo cuando algún valor es distinto de cero; Enter en un campo ejecuta «Simular» (el primer botón de envío del formulario), nunca el PDF.
  - Solo presentación y navegación: el motor `app/simulador_pension/**`, las validaciones, la autorización, el CSRF, el PDF y la auditoría no cambian. Sin dependencias, tipografías, scripts ni librerías nuevas.
  - Documentación en `docs/SIMULADOR_USO.md`, `docs/SIM_RV_V1_REQUIREMENTS_MATRIX.md`, `docs/specs/SIM_WIZARD_SPEC.md` y `docs/UI_DESIGN_SYSTEM.md`.

- **Nuevo aspecto de la agenda, contraste del historial y logo como acceso al sitio** (CRM-AGENDA-3-LOOK)
  - La página Agenda reproduce la referencia visual aprobada (la carpeta `docs/ui/referencia/agenda/` se retiró de `main` al cerrar la tarea): vista de semana como
    cuadrícula por horas (lunes a viernes, 09:00–19:00, reuniones simultáneas en carriles, día de hoy resaltado con la
    línea de la hora actual), leyenda de responsables con tonos que filtra, resumen de la semana (agendadas, realizadas,
    no asistidas y canceladas) y lista de próximas reuniones agrupada por día.
  - La tarjeta «Reunión» y el formulario de agendar/reagendar usan el nuevo diseño (ficha de fecha, responsable con su
    tono, duración y modalidad como botones).
  - El historial del lead (Seguimiento y Notas Internas) usa `--surface-soft`, el mismo fondo de la solicitud original,
    para que contraste; el tema oscuro no cambia.
  - La barra superior pierde el botón «Home»: el logo de TPI pasa a ser el enlace al sitio público (solo con sesión y
    con la URL aprobada, en pestaña nueva con `rel="noopener noreferrer"`).
  - Solo estética: las reglas de la agenda, los permisos, la privacidad de los leads ajenos y el CSRF no cambian.
    Documentación en `docs/AGENDA_USO.md` y `docs/UI_DESIGN_SYSTEM.md`.

- **Armonía visual del CRM aplicada desde la referencia aprobada** (CRM-UI-1-ARMONIA-VISUAL)
  - Se reproduce en `app/web/` la referencia aprobada por el humano (`docs/ui/referencia/ui1/`): un solo estilo de botones, campos, tarjetas y chips de estado; iconos de sol/luna (tema), cerrar sesión y exportar XLSX; logo más grande; y los textos que el humano pidió retirar (la bajada de la lista de leads, la bajada técnica del dashboard y el aviso de la migración 008 del detalle del lead).
  - Tipografía **Plus Jakarta Sans alojada en el propio sitio** (`app/web/static/fonts/PlusJakartaSans-latin.woff2` + `OFL.txt`), con `@font-face { font-display: swap; }` y sin pedidos a `fonts.googleapis.com` ni `fonts.gstatic.com`.
  - El listado de leads muestra la columna **Edad** (años cumplidos, calculada en la consulta) en lugar del RUT; la búsqueda por RUT sigue funcionando y el detalle conserva el RUT completo para quien puede verlo. El enmascarado de RUT, correo y teléfono no cambia.
  - El botón de tema es un icono accesible con `aria-label`, `title` y `aria-pressed`; el chip de ambiente solo aparece en la barra superior. Sin cambios de rutas, permisos, HTMX, CSRF ni consultas (salvo la edad); la exportación XLSX conserva exactamente sus columnas permitidas.

- **Publish a ECR: esperar el escaneo hasta 20 minutos y fallar con mensajes claros** (H3.2-ECR-SCAN-WAIT)
  - El paso de escaneo de `publish-dev-ecr-images.yml` espera hasta `SCAN_TIMEOUT_MINUTES=20` minutos (sondeo cada `SCAN_POLL_SECONDS=15` s) a que ambas imagenes (`tpi-dev-app` y `tpi-dev-caddy`) tengan el escaneo `COMPLETE`, con gate fail-closed: `CRITICAL=0` y `HIGH=0` en ambas imagenes; `IN_PROGRESS` nunca cuenta como exito y los tags siguen siendo inmutables.
  - Los fallos se distinguen con mensajes propios: (a) el escaneo no termino en el plazo, aclarando que NO hay hallazgos verificados, con los digests y el procedimiento de recuperacion; (b) termino en `FAILED` o `UNSUPPORTED_IMAGE`; (c) hay hallazgos HIGH/CRITICAL, con el detalle como hasta ahora.
  - La logica de espera se extrae a `scripts/release/wait_for_ecr_scan.py` (CLI de AWS inyectable para pruebas). Sin cambios de permisos IAM/OIDC ni de la politica de tags ni de la publicacion de imagenes.
  - Recuperacion cuando el publish falla por el escaneo: revisar el estado del escaneo de ambos digests, borrar las dos imagenes del release (los tags son inmutables, lo hace el humano) y relanzar el workflow con el mismo SHA; documentada en `docs/DEV_EB_DEPLOYMENT_RUNBOOK.md`.
  - Pruebas nuevas `tests/unit/test_ecr_scan_wait.py` y `tests/security/test_ecr_scan_wait_workflow.py`.

- **Lifecycle de ECR compatible con rollback: conservar 100 imágenes** (H3.2-ECR-LIFECYCLE)
  - La política de lifecycle de ECR de AWS DEV (`deployment/ecr/lifecycle-policy.json`) pasa la regla de retención de `imageCountMoreThan: 20` a `imageCountMoreThan: 100`, para que el LKG y los candidatos de rollback no se expiren al acumularse publicaciones. La regla 1 (capas sin etiqueta a los 7 días) no cambia.
  - Nuevo test sin AWS (`tests/unit/test_ecr_lifecycle_policy.py`) que lee la política y rompe CI si no hay reglas, hay prioridades repetidas, una regla expira por antigüedad imágenes con etiqueta o el conteo de retención baja de 100.
  - Nuevo `docs/ECR_LIFECYCLE_POLICY.md` con el procedimiento de aplicación (put/get-lifecycle-policy y vista previa), verificación, reversa y las comprobaciones de digests del LKG que se mantienen. La aplicación en AWS DEV la ejecuta el humano.

- **Ventana de validación abierta con aviso de valores referenciales** (SIM-RV-V1-VENTANA)
  - Por decisión del humano (2026-10-14) la ventana validada del simulador queda abierta: se eliminan el estado «bloqueado», el corte de 90 días y el 422 por vencimiento, y la simulación se genera para cualquier fecha de simulación (la fecha actual de `America/Santiago`).
  - El formulario muestra siempre un aviso de que los resultados son valores referenciales (no vinculantes) y el PDF lo indica de forma explícita en la sección «Supuestos y advertencias»; desaparece el aviso condicional de ventana de validación vencida en pantalla y en el PDF.
  - El motor `app/simulador_pension/**` no cambia: conserva `VENTANA_VALIDADA` y su `warnings.warn` informativo (no llega a pantalla ni al PDF).

- **Ajustes de uso del CRM y del simulador** (SIM-UX-AJUSTES)
  - Los errores de validación del formulario del simulador (p. ej. edad fuera de rango) se muestran en la misma pantalla, en un aviso arriba del formulario, conservando lo ingresado, con HTTP 422 y mensaje claro en español; ya no se responde con una pantalla de texto aparte.
  - En el detalle del lead se elimina el botón antiguo «Abrir simulación» y queda solo «Abrir simulador» del panel nuevo (visible para `executive`, `ceo` y `cto`).
  - Cabecera del CRM: «Volver al sitio» pasa a «Home» y «Salir» pasa a «Cerrar sesión».
  - El CRM deja de llamarse «CRM Lite»: ahora se muestra «CRM» en títulos de página, cabecera, insignia, kickers, login y la app Streamlit.

- **Ficha PDF «Estudio de pensión»** (SIM-FICHA-PDF)
  - El PDF del simulador pasa a carta apaisada (792 × 612 pt) con el formato de la ficha «Estudio de pensión» de TPI: banda azul marino `#0f243e` con tratamiento y nombre del cliente, título «ESTUDIO DE PENSIÓN» y fecha; fila de datos (fecha de nacimiento, cónyuge, tasa de venta y valor UF); tablas de «OPCIÓN I» (Renta Vitalicia Inmediata + Rescate Total) y «OPCIÓN II» (Aumento Temporal de Pensión + Inflación Futura 4% + Rescate Total) cuando hay aumento temporal; pie con el nombre del ejecutivo y el contacto corporativo en texto plano; y banda inferior azul marino con el logo oficial (`official-logo-on-dark.png`).
  - Cálculos derivados verificados con datos sintéticos: Rescate Total = pensión × meses garantizados; `$` Valor Actual = pensión × valor UF; Valor Futuro = Valor Actual × 1,04^años del aumento; Rescate Total de la Opción II = pensión aumentada × meses del aumento + pensión base × (meses garantizados − meses del aumento).
  - Se conservan la leyenda «Estimación referencial no vinculante», la versión del modelo, el código de verificación, el escape de marcado, los metadatos genéricos sin PII y la ausencia de RUT, correo y teléfono del lead; la renta temporal con RVD conserva su sección con la nueva apariencia.

### 🔧 Corregido

- **Línea de tiempo del lead: no fallar con simulaciones registradas antes de guardar sus entradas** (SIM-HISTORIAL-EVENTOS-ANTIGUOS)
  - Las simulaciones registradas antes de `SIM-EVIDENCIA-ENTRADAS` (2026-10-16) solo conservan el escenario, la versión del modelo y el código de verificación (la vista devuelve `entradas` y `resultado` en `NULL`). El detalle del lead dejaba de renderizar con un 500 porque la plantilla encadenaba atributos de la evidencia (`item.entradas.causante.sexo`) sobre un valor indefinido.
  - La presentación (`app/web/presentation.py`) ahora normaliza las entradas y el resultado a una forma segura (cada campo con clave fija y fallback `None`) y marca los eventos antiguos con `es_legacy`. La plantilla muestra para ellos «Simulación generada» con ejecutivo, escenario, versión del modelo y código, más la nota «Registro anterior al guardado de entradas: solo se conservan escenario, version y codigo», sin detalle desplegable de entradas.
  - La presentación y la plantilla toleran cualquier dato faltante o nulo de la evidencia (entradas o resultado ausentes, causante ausente, beneficiarios vacíos, beneficiarios con campos faltantes y fechas nulas) sin producir un 500; los eventos con evidencia completa se muestran como hasta ahora (entradas, causante, beneficiarios y resultado).

---

## [0.2.0] - 2026-10-12

### ✅ Agregado

- **Logo oficial de CRM Lite** (#64)
  - Reemplaza el logo temporal por el logo oficial de Tu Pensión Inteligente.
  - Se renderiza en la cabecera y en la pantalla de acceso de CRM Lite.
  - Servido como recurso estático local (`app/web/static/img/official-logo-on-light.png` y `app/web/static/img/official-logo-on-dark.png`), sin cargas desde orígenes externos.
  - Variante para tema oscuro (`official-logo-on-dark.png`) seleccionada vía CSS.
  - Texto alternativo accesible en ambas instancias.

### 🔒 Seguridad

- **Mitigación de CVE-2026-85091 (zlib)** (#65)
  - Se fija `zlib=1.3.2-r1` en la imagen de la aplicación (`Dockerfile`).
  - Se actualiza `zlib` en la imagen de Caddy (`deployment/caddy/Dockerfile`).
  - Se actualizan los contratos de supply chain y el test de imagen de la aplicación.

## [0.1.0] - 2026-07-31

### ✅ Agregado

- **Validación Completa MVP1**
  - Validación de conexión a PostgreSQL
  - Validación de catálogos (género, estado civil, AFP)
  - Flujo completo de registro (persona → lead → consentimientos)
  - Documentación de validación detallada

- **Documentación Actualizada**
  - README.md mejorado con estado de validación
  - Nuevo documento: [docs/MVP1_VALIDACION.md](docs/MVP1_VALIDACION.md)
  - Nuevo documento: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md)
  - Nuevo documento: CHANGELOG.md (este archivo)

- **Herramientas de Validación**
  - Script: `test_connection.py` - Validar conexión a BD
  - Script: `test_solicitud_flow.py` - Validar flujo de registro
  - Script: `explore_schema.py` - Explorar estructura de tablas
  - Script: `generar_informe.py` - Generar reporte de validación
  - Script: `check_postgres.py` - Verificar usuarios de BD
  - Script: `check_streamlit.py` - Verificar importación de Streamlit
  - Script: `list_tables.py` - Listar tablas del esquema

- **GitHub Actions CI/CD**
  - Workflow `.github/workflows/ci.yml` para:
    - Linting (ruff, black)
    - Type checking (mypy)
    - Pruebas unitarias
    - Cobertura de código
    - Auditoría de seguridad

### 🔧 Corregido

- **Problema 1:** Credenciales incorrectas en `.env`
  - Usuario `tpi_app` no existe
  - Solución: Usar usuario `postgres` con contraseña correcta

- **Problema 2:** Módulo `psycopg.pool` no disponible
  - psycopg v3 separó pool en paquete independiente
  - Solución: Instalar `psycopg-pool` y actualizar imports

- **Problema 3:** URL de conexión con prefijo SQLAlchemy
  - `ConnectionPool` requiere formato `postgresql://` no `postgresql+psycopg://`
  - Solución: Actualizar `get_database_url()` en `app/config/settings.py`

- **Problema 4:** Parámetro `row_factory` inválido en constructor
  - `psycopg_pool.ConnectionPool` no acepta `row_factory` en constructor
  - Solución: Aplicar `row_factory` en `get_connection()` después de obtener conexión

- **Problema 5:** Columnas faltantes en INSERT de `leads`
  - Query no incluía columnas requeridas: `fecha_ingreso`, `origen_lead`, `fuente_actual`
  - Solución: Agregar columnas y parámetros correspondientes

- **Problema 6:** Columna `id_persona` faltante en INSERT de `consentimientos`
  - Tabla requiere `id_persona` pero no se insertaba
  - Solución: Incluir `id_persona` en parámetros de INSERT

### 📋 Cambios

- Actualizar archivo `.env` con credenciales correctas
- Actualizar `app/config/settings.py` para URL de conexión correcta
- Actualizar `app/database/connection.py` para psycopg_pool compatible
- Actualizar `app/repositories/solicitud_repository.py` con INSERT correcto
- README.md completamente reescrito con información de validación
- Agregar documentación de seguridad en SECURITY.md

### 📚 Documentación

- [x] Documento de validación MVP1 completo
- [x] Estado del proyecto documentado
- [x] Roadmap detallado
- [x] Métricas y cobertura
- [x] Pasos siguiente claros

---

## [0.0.1] - 2026-07-30 (Initial Release - Anterior a esta validación)

### ✅ Agregado

- Estructura base Streamlit con 3 páginas
- Conexión a PostgreSQL con pool
- Modelo de datos completo
- Validadores (RUT, email, teléfono)
- Catálogos dinámicos
- Suite de pruebas unitarias
- GitHub Actions workflow
- Documentación arquitectura
- Docker y docker-compose
- License MIT
- Contributing guide
- Security policy

### 📋 Conocidos

- Sin autenticación (es MVP)
- Sin rate limiting (es MVP)
- Validadores secundarios necesitan revisión

---

## Cómo Contribuir

Para contribuir cambios a este changelog:

1. Crea una rama: `git checkout -b feature/description`
2. Haz tus cambios
3. Actualiza este CHANGELOG.md con:
   - Sección `[Unreleased]` si aún no existe
   - Categorías: Added, Changed, Deprecated, Removed, Fixed, Security
4. Commit con mensaje descriptivo
5. Push y abre Pull Request

---

## Versionado

Este proyecto sigue [Semantic Versioning](https://semver.org/):

- MAJOR: Cambios incompatibles
- MINOR: Funcionalidades nuevas compatibles
- PATCH: Correcciones de bugs

**Versión Actual:** 0.2.0  
**Próxima Versión:** 0.3.0 (por definir)

---

## Histórico de Versiones

| Versión | Fecha | Estado | Hito |
|---------|-------|--------|------|
| 0.2.0 | 12 Oct 2026 | 🚀 RELEASE DEV | Logo oficial de CRM Lite + mitigación zlib |
| 0.1.0 | 31 Jul 2026 | ✅ VALIDADO | MVP1 Completado |
| 0.0.1 | 30 Jul 2026 | ✅ INICIAL | Estructura Base |

---

**Última actualización:** 12 Octubre 2026  
**Responsable:** Equipo TPI Back-office  
**Contacto:** dev@tupensioninteligente.cl
