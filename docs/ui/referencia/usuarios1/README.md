# Referencia visual aprobada: mantención de usuarios (2026-12-15)

Maqueta **aprobada por el humano** para la tarea `CRM-USUARIOS-3-AJUSTES`. El Developer **no inventa el diseño**, lo reproduce.
Se retira de `main` cuando la tarea quede cerrada. Se vio en escritorio, en celular (375 px, la lista) y en tema oscuro (la ficha), con datos inventados y
sin base de datos.

## Qué contiene

| Ruta | Para qué |
|---|---|
| `app/web/templates/usuarios.html` | Lista: encabezado como Leads, alta plegada sin perfil preelegido, chips de estado y «Gestionar» |
| `app/web/templates/usuario_ficha.html` | **Nueva.** Ficha del usuario: Perfil, Clave y Acceso (baja o reactivación) |
| `app/web/templates/usuario_macros.html` | **Nueva.** Chips de estado, compartidos por la lista y la ficha |
| `app/web/templates/usuario_baja.html` | Confirmación de baja |
| `app/web/templates/cambiar_clave.html` | Clave actual, nueva y repetida; texto distinto cuando el cambio es obligatorio |
| `app/web/templates/base.html` | Solo agrega el acceso a «Cambiar clave» (llave) junto a la salida |
| `app/web/templates/login.html` | Solo cambia «Correo electrónico» por «Usuario» y quita los textos de ejemplo |
| `app/web/static/css/usuarios.bloque.css` | Bloque que se agrega **al final** de `app/web/static/css/app.css` |

Las plantillas se copian a la misma ruta dentro de `app/` (la ruta dentro de esta carpeta es la de destino), ignorando
diferencias de fin de línea.

## Lo que las plantillas esperan del código

- **Ruta nueva** `GET /usuarios/{id_usuario}`: solo Socios (403 a los demás) y 404 si no existe. Contexto: `target` (`id_usuario`,
  `nombre`, `usuario`, `profile_key`, `profile_label`, `activo`, `debe_cambiar_clave`, `leads`, `reuniones`), `es_propio`,
  `profiles`, `csrf_token` y `flash_message`.
- Los cambios de perfil, clave y la reactivación hechos desde la ficha **vuelven a la ficha** con su mensaje; la baja vuelve a la
  lista.
- `cambiar_clave.html` recibe `must_change` y `error`, envía `clave_actual`, `clave` y `clave_repetida`, y no marca ningún
  enlace del menú como activo.
- Toda pantalla con sesión que use `base.html` recibe `can_view_executive_dashboard`, para que el menú no cambie entre páginas.
- Las pruebas que buscan el marcado anterior se actualizan; las métricas de valores distintos de `scripts/ui_css_audit.py` no
  suben con este bloque (solo aumenta la cantidad de reglas).

## Capturas

El humano las revisó antes de aprobar; no se versionan.
