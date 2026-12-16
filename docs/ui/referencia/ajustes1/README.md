# Referencia visual aprobada: barra por perfil y arreglos de pantalla (ajustes1, 2026-12-16)

Maqueta aprobada por el humano el 2026-12-16 para la tarea `CRM-UI-6-BARRA-Y-ARREGLOS`. El Developer **no inventa el diseño**, lo
reproduce. Se retira de `main` cuando la tarea esté cerrada.

## Qué contiene

| Ruta | Para qué |
|---|---|
| `app/web/templates/base.html` | Barra con menú plegable, datos del perfil dentro del menú y clase de color por perfil |
| `app/web/static/js/menu.js` | Decide si la barra va completa, apretada o con hamburguesa |
| `app/web/static/css/ajustes.bloque.css` | Colores por perfil, menú, campos de fecha y hora en iPhone y tabla de Usuarios hasta 900 px |

## Lo que se ve

- **Socio:** barra en el tono contrario al tema (oscura con pantalla clara, clara con pantalla oscura).
- **Coordinador:** barra verde TPI en ambos temas.
- **Runner:** igual que hoy, y nunca tiene hamburguesa (solo Leads y Agenda).
- **Socio y Coordinador:** si las opciones no caben en una línea, se juntan en una hamburguesa que incluye Cambiar clave y Cerrar
  sesión. En el celular el perfil queda rotulado al lado, para no depender solo del color.

## Cómo se aplica

1. Copiar `app/web/templates/base.html` y `app/web/static/js/menu.js` a su ruta.
2. Agregar `ajustes.bloque.css` al final de `app/web/static/css/app.css`.
3. En `app.css`, quitar del corte `@media (max-width: 640px)` las reglas `.users-table` y `.board-table.users-table` (ahora están en el
   corte de 900 px del bloque). Se conserva `.filters-grid.user-form > label`.
4. «Cambiar clave» con los intentos bloqueados no tiene diseño nuevo: ver los criterios de la tarea.
5. Actualizar las pruebas que dependan del marcado de la barra, sin debilitarlas.

## Qué NO es

No cambia rutas, permisos ni lo que cada perfil puede hacer. El color sirve para reconocer la sesión abierta; no es control de acceso.

El desborde de los campos de fecha ocurre en iPhone (Chrome usa ahí el motor de Safari) y no se reproduce en un navegador de
escritorio: se confirma en un teléfono real.
