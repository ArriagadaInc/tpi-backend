# Referencia visual aprobada: adjuntos y selector de fecha y hora (adjuntos1, 2026-12-16)

Maqueta para la tarea siguiente a `CRM-UI-6-BARRA-Y-ARREGLOS`. **No se aplica en esa tarea.** El Developer no inventa el diseño, lo
reproduce. Se retira de `main` cuando su tarea esté cerrada.

## Qué contiene

| Ruta | Para qué |
|---|---|
| `app/web/templates/lead_detail_panel.html` | Zona para arrastrar y soltar archivos en la nota, con lista y «Quitar» |
| `app/web/templates/agenda_form_fields.html` | El calendario de la reunión solo ofrece días hábiles |
| `app/web/static/js/adjuntos.js` | Arrastrar, soltar, acumular y quitar antes de guardar |
| `app/web/static/js/selector_fecha.js` | Calendario y hora en computador, con el estilo de los del teléfono |
| `app/web/static/css/adjuntos.bloque.css` | Estilos de la zona de adjuntos y del selector |

## Cómo se aplica

1. Partir de `main` con la tarea anterior ya integrada.
2. En `base.html`, después de `menu.js`, cargar `adjuntos.js` y `selector_fecha.js` con `defer` y `versioned_static`.
3. Copiar las dos plantillas y los dos archivos de JavaScript a su ruta.
4. Agregar `adjuntos.bloque.css` al final de `app.css`.

## Qué NO es

El servidor sigue validando tipo, tamaño (10 MiB) y cantidad (5) de los archivos: los avisos del navegador solo evitan el viaje de ida
y vuelta. En pantallas táctiles no cambia el selector: se usa el del teléfono.
