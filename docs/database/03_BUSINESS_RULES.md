Estado: vigente
Ambiente de referencia: AWS DEV
Ultima inspeccion: 2026-08-28
Fuente: AWS DEV + scripts versionados + `init_test_database.py`

# 03 Reglas de Negocio

## Gobernanza de estados

### `estado_lead`

Contrato canonico vigente (protocolo de trabajo de los Runners, octubre 2026):

- `nuevo` (sin asignar)
- `asignado` (solo por la operacion de asignacion)
- `sin_contacto`
- `en_seguimiento`
- `reunion_agendada`
- `reunion_realizada`
- `ficha_generada`
- `cerrado`
- `no_interesado`
- `datos_erroneos`
- `no_contactado`
- `perdido`

Interpretacion:

- PostgreSQL almacena el campo como `VARCHAR`; el estado es texto sin restriccion.
- La aplicacion gobierna el vocabulario (`app/models/crm_states.py`).
- No existe catalogo de estados ni ENUM en el esquema fisico validado.
- `pendiente` se trata como alias legacy de `nuevo`.
- `asignado` solo se produce por `assign_lead`; no se ofrece en el selector generico.
- No hay transiciones restringidas en esta version: cualquier estado puede pasar
  a cualquier otro, salvo `asignado` (reservado a la asignacion).

### `estado_asignacion`

Current canonical active value:

- `activa`

Reglas:

- usar `activa` como unico valor canonico activo
- no escribir variantes en mayusculas/minusculas ni sinonimos semanticos
- mantener el valor canonico centralizado en codigo

## Contrato de asignacion para H3.3

H3.3 implements initial assignment only.

Permitido:

- create a new active assignment when none exists
- update the lead state to `asignado` as part of the same transaction
- record audit metadata for the event

No permitido:

- reassignment
- auto-assignment
- closing the previous assignment silently
- direct generic transition to `asignado`

If an active assignment already exists:

- return a business conflict
- do not modify any row

## Regla de transicion

`estado_lead='asignado'` must only be produced by the assignment operation.

Esto implica:

- la UI no debe ofrecer `asignado` en el selector generico de estados
- el backend debe rechazar `update_lead_status(..., "asignado")`
- la capa de servicio solo debe permitir `asignado` a traves de `assign_lead`

## Actor y asesor

- actor = authenticated user who executes the operation
- advisor = selected `id_asesor` that receives the lead

Son conceptos separados.

El contrato actual de H3.3 no requiere mapear el usuario autenticado a un
registro de asesor.

## `asignado_por`

The operational assignment row stores `asignado_por` as a technical actor
identifier.

Regla actual:

- usar `AuthenticatedUser.subject`
- mantenerlo estable y no orientado a presentacion
- no usar `display_name`
- no usar un mapping de asesor para H3.3

This value must fit the declared `VARCHAR(150)` contract.

## Contrato de privilegio minimo

```ini
auditoria = append-only para tpi_app
asesores = read-only para tpi_app
asignaciones = create/read para H3.3 inicial
```

## Modelo transaccional

```text
BEGIN
  validate authenticated user
  validate lead
  validate advisor
  lock lead
  check active assignment
  insert assignment
  update lead -> asignado
  register audit
COMMIT
```

If any step fails:

```text
ROLLBACK
```

## Reglas de concurrencia

The design must prevent two active assignments for the same lead.

Layered protection:

1. transaction boundary
2. `SELECT ... FOR UPDATE` on the lead
3. validacion de aplicacion
4. indice UNIQUE parcial sobre asignaciones activas
5. manejo explicito de conflictos por unicidad

Nota operativa:

- el lead se bloquea con `SELECT ... FOR UPDATE`
- el asesor se valida en modo solo lectura
- H3.3 no necesita lock de escritura sobre `tpi.asesores`

## Reglas de `tpi.estudios_pension` (migracion 012)

- Un estudio guarda entre 1 y 10 simulaciones (`simulaciones` JSONB, CHECK de arreglo y de cantidad).
- `datos_fijos` es un objeto JSON (CHECK de forma); `datos_fijos` y `simulaciones` tienen un tamano de
  texto de hasta 8192 bytes cada uno.
- `nombre_cliente` solo se guarda cuando el estudio no tiene lead (`id_lead IS NULL`): el nombre de un
  lead sale de `tpi.personas` y no se copia a la tabla.
- Un estudio vive hasta que alguien lo elimina: el autor y los Socios pueden borrarlo; `tpi_app` recibe
  `DELETE` solo sobre esta tabla.
- `id_lead` es opcional y su FK es `ON DELETE CASCADE`: si se borra el lead se borran sus estudios (los
  datos personales del estudio no sobreviven al lead); los estudios sin lead no se tocan.
- Se guardan las condiciones de cada simulacion, nunca los resultados: los resultados se recalculan al
  abrir el estudio con la fecha del dia.

## Reglas de `tpi.usuarios` (migracion 013)

- `usuario` es unico sin distinguir mayusculas (indice `usuarios_usuario_lower_uq` sobre `lower(usuario)`):
  no puede haber dos usuarios que difieran solo en mayusculas/minusculas.
- `rol` admite exactamente los roles que hoy acepta la aplicacion (`app/auth/models.py` y
  `app/auth/simple_dev.py`): `tester`, `admin`, `advisor`, `coordinator`, `executive`, `operations`,
  `readonly`, `ceo`, `cto`. Un rol fuera de ese conjunto se rechaza con `CHECK` (`usuarios_rol_chk`).
- La clave se guarda como huella Argon2id (`password_hash`); nunca en texto ni en logs. La carga de
  usuarios conserva la huella de la configuracion de autenticacion tal cual.
- El enlace `id_asesor` es opcional y no tiene `CASCADE`: borrar un asesor no borra al usuario. Solo
  los roles de cartera (`advisor`/`coordinator`) traen `advisor_id` en la configuracion.
- Los usuarios no se borran: se desactivan con `activo = false`. `tpi_app` no recibe `DELETE` sobre
  `tpi.usuarios`.
- Para crear y desactivar asesores, `tpi_app` recibe `INSERT` y `UPDATE` sobre `tpi.asesores` (se suman
  al `SELECT` existente); sigue sin `DELETE`.
- Estado actual: desde el 2026-12-15 (`CRM-USUARIOS-2-MODULO` desplegado en DEV) se entra con los usuarios de esta tabla y los
  Socios los administran en la pantalla «Usuarios». `scripts/dev_usuarios.py` solo modifica el secreto y ya no cambia quien
  puede entrar.

## Reglas del embudo de 8 estados y el motivo de pérdida (migracion 014)

- El embudo de 8 estados aprobado por los socios es `nuevo`, `asignado`, `en_tramite`, `en_seguimiento`,
  `reunion_agendada`, `reunion_realizada`, `cerrado` y `perdido`. La migracion 014 NO crea `en_tramite`
  (aun no lo usa nadie); el resto ya existe en el vocabulario actual de la aplicacion.
- `tpi.leads` gana `motivo_perdida` (`VARCHAR(50)`, nullable) y `detalle_perdida` (`TEXT`, nullable).
  `motivo_perdida` solo aplica cuando `estado_lead = 'perdido'`; `detalle_perdida` es el detalle opcional.
- Conversión de estados de la migracion (sin tocar la aplicacion ni el historial `cambio_estado_lead`):
  `sin_contacto -> asignado`; `ficha_generada -> reunion_realizada`; `no_interesado`, `datos_erroneos`,
  `no_contactado` y `perdido -> perdido`.
- Motivo de pérdida asignado a los que quedan en `perdido`: `no_interesado = 'no le interesa'`;
  `datos_erroneos = 'datos erróneos'`; `no_contactado = 'no contestó en 14 días'`; `perdido = 'otro'`.
- Los seis motivos válidos del embudo (lista aprobada por el humano) son, con estos valores exactos en
  `tpi.leads.motivo_perdida`: `no le interesa`, `no contestó en 14 días`, `datos erróneos`,
  `se arrepintió en el trámite`, `pidió no ser contactado` y `otro`. La migración 014 los fija con un
  `CHECK` idempotente (`leads_motivo_perdida_chk`) que acepta `NULL` (leads que no están perdidos) o uno de
  esos seis; la reversa lo elimina.
- La conversión se audita con una accion propia (`migracion_embudo_estados`, `tabla_afectada = 'tpi.leads'`),
  distinta de `cambio_estado_lead`, de modo que ni el funnel ni la métrica de «estancado» la cuentan como un
  movimiento hecho por una persona (ambas leen `tpi.v_historial_estado_lead`, que solo expone
  `cambio_estado_lead`).
- La migracion es repetible (idempotente) y reversible: la reversa restaura el `estado_lead` desde la
  auditoria propia y elimina las dos columnas.

## Trabajo futuro aun no implementado

- `reassign_lead(...)`
- advisor workload automation
- SLA rules
- scoring
- auto-derivation logic

Esto permanece fuera del alcance de H3.3.
