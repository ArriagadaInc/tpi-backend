Estado: vigente
Ambiente de referencia: AWS DEV
Validacion fisica AWS DEV: completa para privilegios de `tpi_app`
Ultima inspeccion: 2026-09-03
Fuente: privilegios efectivos en AWS DEV + scripts versionados + `init_test_database.py`

# 05 Seguridad y Acceso

## Principios

- no versionar secretos
- `.env` es local y no versionado
- AWS y produccion deben recibir configuracion por variables de entorno o un
  gestor de secretos
- aplicar privilegios minimos
- fallar en cerrado si faltan autenticacion o SSL

## Roles

### `tpi_admin`

- rol administrativo
- se usa para inspeccion, bootstrap y migraciones
- no debe ser usado por el runtime de la aplicacion

### `tpi_app`

- rol de runtime de la aplicacion
- usado por el backoffice en local, testing, AWS DEV y futura produccion
- debe operar con privilegios minimos

## Evidencia AWS DEV post-006

Hallazgo confirmado:

- `tpi_app` tiene `USAGE` sobre el esquema `tpi`
- no existen membresias de roles para `tpi_app`
- `rolinherit = false`
- no existe herencia que explique permisos adicionales
- `INSERT` sobre `tpi.auditoria` es `true`
- la evidencia fue obtenida con `scripts/sql/inspect_dev_tpi_app_privileges_readonly.sql`

## Matriz de privilegios

### Leyenda

- **OBSERVADO AWS DEV**: privilegio efectivo medido en la instancia real
- **VERSIONADO REPO**: privilegio declarado por scripts versionados
- **REQUERIDO H3.3**: minimo necesario para el flujo de asignacion inicial

| Objeto | OBSERVADO AWS DEV | VERSIONADO REPO | REQUERIDO H3.3 | Estado |
| ------ | ----------------- | --------------- | -------------- | ------ |
| `schema tpi` | `USAGE = true` | `USAGE = true` | `USAGE = true` | alineado |
| `tpi.personas` | `SELECT/INSERT/UPDATE = true`, `DELETE = false` | `SELECT/INSERT/UPDATE` | fuera de alcance H3.3 | drift historico tolerado por ahora |
| `tpi.leads` | `SELECT/INSERT/UPDATE/DELETE = true` | `SELECT/INSERT/UPDATE` | `SELECT/UPDATE` | drift historico fuera del alcance de 006 |
| `tpi.asesores` | `SELECT = true`; `INSERT/UPDATE/DELETE = false` (pre-013) | `SELECT` (006) + `INSERT/UPDATE` (013, para crear y desactivar asesores) | `SELECT` | alineado post-006; `INSERT/UPDATE` agregados por 013 (aplicada el 2026-12-15; verificado: `tpi_app` con `SELECT/INSERT/UPDATE` y sin `DELETE`) |
| `tpi.asignaciones` | `SELECT/INSERT = true`; `UPDATE/DELETE = false` | `SELECT/INSERT` | `SELECT/INSERT` | alineado post-006 |
| `tpi.auditoria` | `INSERT = true`; `SELECT/UPDATE/DELETE = false` | `INSERT` | `INSERT` | alineado post-006; append-only |
| `tpi.v_asignacion_auditoria` (vista 007) | no existe aun en AWS DEV (007 pendiente de Human Gate) | `SELECT` a `tpi_app`; `REVOKE ALL` a `PUBLIC` | `SELECT` a `tpi_app`; sin privilegios para `PUBLIC` | pendiente post-007 |
| `tpi.v_historial_simulaciones` (vista 009) | no existe aun en AWS DEV (009 pendiente de Human Gate) | `SELECT` a `tpi_app`; `REVOKE ALL` a `PUBLIC` | `SELECT` a `tpi_app`; sin privilegios para `PUBLIC`; sin `SELECT` directo sobre `tpi.auditoria` | pendiente post-009 |
| `tpi.estudios_pension` (tabla 012) | creada el 2026-12-09 en AWS DEV (012 aplicada por el humano); verificado: `tpi_app` con `SELECT/INSERT/UPDATE/DELETE` y sin privilegios para `PUBLIC` | `SELECT/INSERT/UPDATE/DELETE` a `tpi_app`; `REVOKE ALL` a `PUBLIC` | `SELECT/INSERT/UPDATE/DELETE` a `tpi_app`; sin privilegios para `PUBLIC` | alineado post-012 |
| `tpi.usuarios` (tabla 013) | creada el 2026-12-15 en AWS DEV (013 aplicada por el humano); verificado: `tpi_app` con `SELECT/INSERT/UPDATE`, sin `DELETE` y sin privilegios para `PUBLIC` | `SELECT/INSERT/UPDATE` a `tpi_app`; `REVOKE ALL` a `PUBLIC` | `SELECT/INSERT/UPDATE` a `tpi_app`; sin privilegios para `PUBLIC`; sin `DELETE` | alineado post-013 |

`tpi.estudios_pension` es una tabla nueva sobre la que `tpi_app` recibe `DELETE` por diseno
(como `tpi.api_idempotency`): un estudio de pension guardado dura hasta que alguien lo elimina (el autor o los Socios),
asi que la aplicacion necesita poder borrar filas de esa tabla. Es un `DELETE` limitado a esta tabla
nueva; esta migracion no concede `DELETE` sobre `tpi.auditoria` (append-only), `tpi.leads` ni ninguna otra tabla
(`tpi_app` ya tiene `DELETE` sobre `tpi.leads` por deriva historica: ver su fila en la tabla de arriba).

La tabla guarda datos personales de forma indefinida (sexo y fechas de nacimiento del cliente y su
familia, saldo y, sin lead, el nombre), por lo que el procedimiento de supresion de datos de
`CRM-NO-CONTACTAR-1` (Ley 21.719) debe incluir `tpi.estudios_pension`.

`tpi.usuarios` (migracion 013) es una tabla nueva sobre la que `tpi_app` recibe `SELECT, INSERT,
UPDATE` (sin `DELETE`): los usuarios no se borran, se desactivan con `activo = false`. Guarda la huella
Argon2id de la clave (`password_hash`), un dato sensible: nunca se guarda ni se imprime la clave en texto,
y la carga (`scripts/load_usuarios.py`) conserva la huella de la configuracion sin exponerla. La misma
migracion suma `INSERT, UPDATE` a `tpi_app` sobre `tpi.asesores` para que los Socios puedan crear y
desactivar asesores; `tpi_app` sigue sin `DELETE` sobre `tpi.asesores`. La migracion se aplico en AWS DEV el 2026-12-15 y la
tabla se cargo con los 7 usuarios actuales (huella conservada); desde `CRM-USUARIOS-2-MODULO` la aplicacion autentica contra
ella (`DatabaseAuthProvider`).

**Continuidad de identidad (`subject`), F-6:** antes el `AuthenticatedUser.subject` venia de la configuracion de usuarios
(`AUTH_USERS_JSON`, un string estable arbitrario); desde `CRM-USUARIOS-2-MODULO` es `str(id_usuario)` (el UUID de `tpi.usuarios`).
El subject solo gobierna permisos en `tpi.estudios_pension` (``creado_por_subject``); en el resto (adjuntos, auditoria, agenda) se
guarda como etiqueta historica. Impacto declarado: los estudios sin lead guardados ANTES del despliegue por un Runner/Coordinador
dejan de ser "propios" de ese usuario (no los podra editar/eliminar ni cuentan para su tope); los Socios los siguen viendo todos.
Verificacion de solo lectura antes del gate: `scripts/sql/inspect_estudios_subject_continuity_readonly.sql` (cuenta las filas de
`tpi.estudios_pension` cuyo `creado_por_subject` no es un UUID de `tpi.usuarios`). Si devuelve filas, hace falta una tarea previa
que conserve el subject historico antes de desplegar.

Resultado en AWS DEV el 2026-12-15, antes del despliegue (ejecutada por el humano): 6 estudios con un creador ajeno a
`tpi.usuarios`, subjects `diego-operaciones` (5) y `dev-alvaro-operaciones` (1), que por los nombres son los dos Socios. Los
Socios ven, editan y eliminan todos los estudios, asi que no se pierde acceso y se desplego sin tarea previa.

## Drift de seguridad

Antes de `006` existia una divergencia real entre los tres planos. El estado fisico observado despues de la migracion es:

1. **AWS DEV observado**
2. **repo/versionado**
3. **requerido por H3.3**

Ejemplos concretos:

- AWS DEV ya tiene los permisos minimos H3.3 sobre `tpi.asesores`, `tpi.asignaciones` y `tpi.auditoria`
- `001_create_tpi_app_role.sql` ya declara parcialmente permisos sobre
  `tpi.asesores` y `tpi.asignaciones`
- AWS conserva `DELETE` historico sobre `tpi.leads` y no se revoco mediante `006`

No se debe reconciliar esta realidad silenciosamente.

## Contrato minimo H3.3

Para la asignacion inicial, el minimo operativo es:

- `tpi.asesores`: `SELECT`
- `tpi.asignaciones`: `SELECT`, `INSERT`
- `tpi.auditoria`: `INSERT`
- `tpi.leads`: `SELECT`, `UPDATE`

Estado: OBSERVADO en AWS DEV despues de `006`.

`UPDATE` y `DELETE` sobre `tpi.asignaciones` no forman parte de H3.3 inicial.

## Auditoria

El codigo inserta trazabilidad en `tpi.auditoria`.

Actualmente la aplicacion debe tratar esa tabla como **append-only**:

- `INSERT` permitido
- `UPDATE` no requerido
- `DELETE` no requerido

El retorno de la insercion no debe depender de leer columnas de auditoria
posteriores.

En la practica operativa:

- `tpi.asesores` es read-only para `tpi_app`
- `tpi.auditoria` es append-only para `tpi_app`
- `tpi.asignaciones` solo requiere create/read para la asignacion inicial

## Vista de trazabilidad (migracion 007)

La migracion `007` introduce `tpi.v_asignacion_auditoria`, un read model de solo
lectura que permite a la aplicacion leer la trazabilidad de asignacion **sin**
conceder `SELECT` directo sobre `tpi.auditoria`.

- `PUBLIC` no recibe ningun privilegio sobre la vista (`REVOKE ALL ... FROM PUBLIC`).
- Unicamente `tpi_app` recibe `SELECT` sobre la vista.
- `tpi_app` conserva `SELECT/UPDATE/DELETE = false` sobre `tpi.auditoria`: la vista
  no amplia esos privilegios directos.
- La aplicacion lee la vista (nunca `tpi.auditoria`) y resuelve el nombre del asesor
  con un `JOIN` seguro hacia `tpi.asesores`.

## Identificador tecnico del actor

H3.3 usa `AuthenticatedUser.subject` como valor de `asignado_por`.

Razones para mantenerlo:

- es estable por contrato
- no es un `display_name`
- no se usa como mapping hacia `id_asesor`
- cabe en `VARCHAR(150)`

Si el proveedor de autenticacion cambia el formato o la longitud, este contrato
debe revalidarse.

## `tpi_app` puede y no puede

### Puede

- conectarse al esquema `tpi`
- leer tablas operativas
- crear y actualizar leads en el flujo de registro
- crear filas de asignacion
- insertar trazabilidad

### No puede

- crear roles
- crear bases de datos
- modificar el esquema ad hoc
- depender de SSL deshabilitado en AWS o produccion

## Seguridad SSL/TLS

- `local`: SSL puede estar deshabilitado
- `testing`: depende del entorno configurado
- `aws-dev`: SSL obligatorio
- `production`: `verify-full` + CA de RDS

## Archivos relevantes

- `scripts/sql/001_create_tpi_app_role.sql`
- `scripts/sql/006_grant_h3_3_assignment_privileges.sql`
- `scripts/sql/inspect_dev_tpi_app_privileges_readonly.sql`

## Configuracion

Contratos admitidos:

- `DATABASE_URL`
- o variables `DATABASE_*` separadas

No almacenar en el repositorio:

- passwords
- tokens
- certificados privados
- cadenas de conexion con secretos embebidos
