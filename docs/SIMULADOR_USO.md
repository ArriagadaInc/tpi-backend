# Simulador de renta vitalicia: uso, límites y mantención

**Versión del modelo:** 1.0.0 · **Revisado sobre** `origin/main` en `ec1d318` (estudio de pensión), 2026-12-09.

Este documento responde tres preguntas: qué casos soporta el simulador (ahora **Estudio de pensión**), qué casos quedan
fuera y qué hay que hacer para que siga siendo confiable con el paso del tiempo. Complementa a
`docs/SIM_RV_V1_MODELO.md` (las ecuaciones), `docs/SIM_RV_V1_PENDIENTES.md` (el trabajo futuro) y `docs/specs/` (las
pantallas y la ficha PDF).

## 1. Qué es y qué no es

* Es una **estimación referencial** de la pensión mensual de una renta vitalicia, en UF. Reproduce el simulador de
  Penta Vida (portal de ejecutivos) dentro de ±1 UF en los 435 casos con que se validó.
* **No es la normativa de la CMF/SP ni el código de Penta.** Se dedujo observando el portal (ingeniería inversa con datos
  ficticios). Algunas constantes son ajustes empíricos, no hechos confirmados (§8.3).
* **No persiste nada al calcular en pantalla.** Solo al descargar el PDF se registra un evento de auditoría de solo
  escritura (§2).
* Todo resultado lleva el aviso «Valores referenciales, no vinculantes».

## 2. Cómo se usa

**Dos entradas al mismo simulador** (misma página, mismo motor y mismas validaciones):

| Entrada | Quién puede | Cómo se llega | Causante |
|---|---|---|---|
| Desde un lead | `executive`, `coordinator` y superusuarios `ceo`/`cto` | Detalle del lead → «Abrir estudio de pensión» | El propio lead: su **sexo y fecha de nacimiento** salen de su ficha (sin ellos no se puede simular). |
| Sin lead (calculadora) | `ceo`/`cto` y `coordinator` | Barra superior → «Estudio de pensión» (`/simulador`) | Se ingresan a mano: **sexo y fecha de nacimiento obligatorios** y un **nombre opcional** que solo aparece en la página y en el PDF. |

El resto de roles recibe 403 en ambas rutas. Cada usuario solo simula leads que puede ver; si no, 404. La calculadora
sin lead no consulta ningún lead. La regla de quién puede abrir la calculadora sin lead vive en un solo lugar
(`app/services/simulador_service.py::SimuladorService.can_simulate_sin_lead`) y la usan tanto la ruta como el enlace de
la barra.

**Cómo está organizada (una sola página):** a la izquierda el formulario en dos tarjetas («Datos de la simulación» con
«Opciones de la renta» plegable, y «Grupo familiar»); a la derecha el panel de resultado, fijo al desplazarse (en celular,
debajo del formulario). No hay «Continuar» ni «Volver». La entrada sin lead agrega una tarjeta «Datos del cliente» (nombre
opcional, sexo y fecha de nacimiento) al principio y no muestra «Volver al lead».

| Zona | Qué se hace |
|---|---|
| Datos del cliente (solo sin lead) | Nombre del cliente (opcional, máximo 120 caracteres), sexo (H/M) y fecha de nacimiento obligatorios. El nombre solo viaja en el POST y solo sale en la página de respuesta y en el PDF. |
| Datos de la simulación | Fecha (solo lectura: hoy, hora de Chile), tipo de pensión, tasa de venta, saldo AFP en UF, valor UF (opcional), meses garantizados, años de diferimiento, meses y % de aumento temporal. «Opciones de la renta» está plegada y se abre sola solo si algún valor es distinto de cero. |
| Grupo familiar | El causante aparece en la primera fila (fijo desde el lead; editable vía «Datos del cliente» en la calculadora sin lead). Se agregan, editan o eliminan un cónyuge y hasta 4 hijos (sexo, fecha de nacimiento, invalidez; en hijos, relación común o no común). |
| Panel de resultado | Empieza con «Aún no hay resultado». «Simular» valida y calcula en el servidor y muestra las tarjetas (Pensión mensual estimada, Saldo total, Tasa de venta; con renta temporal, también meses de diferimiento y renta temporal) conservando lo ingresado. «Descargar PDF» aparece solo cuando hay resultado y genera el PDF registrando la auditoría. |

**Lo que el ejecutivo debe aportar y no se calcula solo:**

* **La tasa de venta.** Hoy se escribe a mano: el portal usa una tasa automática que cambia con el tiempo (2,63% el
  13-oct-2026; 2,88% antes) y no hay fuente automática (§8.4).
* **El saldo en UF.** El saldo del lead está en pesos; el simulador pide UF.
* **El valor UF** solo si se quiere ver equivalentes en pesos en el PDF.

**Mensajes de error frecuentes y qué significan:**

| Mensaje | Causa y qué hacer |
|---|---|
| «El lead no tiene sexo o fecha de nacimiento disponibles para simular.» | Completar esos datos en la ficha del lead. |
| «La edad del causante (N años) está fuera del rango validado (a–b).» | El caso no está respaldado; no se simula (§4). |
| «Un cónyuge inválido no es un escenario soportado por el simulador.» | Fuera de alcance (§5). |
| «renta temporal + RVD solo está reconstruida para causante individual, sin garantía ni aumento» | Con años de diferimiento no se admite familia, garantía ni aumento (§5). |
| Saldo, tasa, meses o porcentajes fuera de rango | Corregir el valor según la tabla de §4. |

**Qué queda registrado al descargar el PDF:** un evento append-only en `tpi.auditoria.detalle` (acción
`simulacion_renta_vitalicia`) con las entradas (incluidas las fechas de nacimiento del grupo familiar), el resultado y
un código de verificación. Sin nombres, RUT, correo ni teléfono. La retención es indefinida (decisión del humano,
2026-10-19). Si falla el registro, **no se entrega el PDF**. En la calculadora sin lead el evento se registra con
`id_lead` NULL (la columna es opcional en el esquema) y con el mismo `detalle`, sin el nombre del cliente.

**Dónde se ve después:** la línea de tiempo del detalle del lead muestra cada simulación generada (junto a asignaciones,
cambios de estado y notas), con el ejecutivo, el escenario, la pensión mensual (UF), el código de verificación y, en un
detalle desplegable, todas las entradas y el resultado registrados (incluidas las fechas de nacimiento del grupo
familiar). Las simulaciones anteriores al 2026-10-16 (antes de `SIM-EVIDENCIA-ENTRADAS`) solo conservan el escenario, la
versión del modelo y el código de verificación; la línea de tiempo las muestra con esos datos y la nota «Registro
anterior al guardado de entradas», sin detalle desplegable. La aplicación lee esa evidencia **solo** a través de la vista
de solo lectura `tpi.v_historial_simulaciones` (migración `009`, `GRANT SELECT` solo a `tpi_app`), nunca de
`tpi.auditoria` directamente. La visibilidad sigue las reglas del detalle del lead (un `advisor` solo ve leads de su
cartera; 404 si no es visible). Las simulaciones de la calculadora sin lead se registran con `id_lead` NULL y, por lo
tanto, no aparecen en la línea de tiempo de ningún lead.

## 2.1 Estudio de pensión (varias simulaciones, guardado e historial)

Desde `CRM-SIM-3-ESTUDIO-PENSION` la herramienta se llama **Estudio de pensión** y permite acumular simulaciones de
renta vitalicia inmediata sobre los mismos datos fijos del cliente.

**Estudio de trabajo.** Junto a «Simular» está «Agregar al estudio de pensión». Cada agregado suma una fila (hasta 10) y
la lista muestra por fila el número, la Opción (I sin aumento temporal, II con aumento), la tasa, los años garantizados,
el aumento temporal (años y %) y la pensión mensual en UF. Cada fila tiene «Eliminar» y la lista un «Limpiar estudio». El
estudio viaja en el formulario (campos ocultos `estudio`, `estudio_huella` y `estudio_id`): no hay estado de trabajo en el
servidor. Los **datos fijos** (sexo y fecha de nacimiento del causante, grupo familiar, saldo y valor UF) no se pueden
cambiar con un estudio en curso: el servidor valida una huella que él mismo emite. El nombre del cliente no es fijo.

**Guardar e historial.** «Guardar estudio» escribe en `tpi.estudios_pension` (el estudio abierto se actualiza si el usuario
es su autor o un Socio; si no, se guarda una copia propia). Tope: 20 estudios por lead y 50 por autor sin lead. El detalle
del lead muestra la tarjeta «Estudios de pensión» y sin lead hay una página «Estudios guardados» (`/simulador/estudios`).
Abrir un estudio (`?estudio=<id>`) lo revalida y recalcula con la fecha de hoy; eliminar pide confirmación y solo lo hace
el autor o un Socio.

**Ficha PDF.** Con filas, «Descargar estudio de pensión (PDF)» genera una sola ficha apaisada con la OPCIÓN I (una fila por
simulación sin aumento: «Simple» primero y garantía ascendente) y la OPCIÓN II (una fila por simulación con aumento, con
las columnas del Excel de la oficina), bloques por tasa, y una leyenda con el código de verificación de cada fila. La
descarga registra un evento de auditoría por fila en una sola transacción. Con el estudio vacío se conserva el PDF de una
sola simulación.

**Fórmulas de la ficha** (ver `docs/specs/SIM_FICHA_PDF_SPEC.md` §4): `$ Valor Actual = pensión × valor UF`; rescate de la
Opción I `= pensión × meses garantizados`; pensión aumentada `= base × (1 + %/100)`; `$ del aumento = aumentada × valor
UF`; `$ Valor Actual de la renta vitalicia = pensión base × valor UF`; **Valor Futuro `= pensión base × valor UF × 1,04
elevado a (meses de aumento / 12)`** (sobre la base, no la aumentada); rescate de la Opción II `= aumentada × meses de
aumento + base × (meses garantizados − meses de aumento)`.

## 3. Casos soportados (todos con tipo de pensión «Vejez edad»)

| Caso | Respaldo | Casos del fixture |
|---|---|---|
| Renta vitalicia inmediata, causante solo | ciega 22/22 | 87 (incluye garantía y aumento) |
| + cónyuge | ciega 24/24 | 59 |
| + garantía (meses) y aumento temporal (meses y %), con o sin cónyuge | ciegas 24/24 y 24/24 | (incluidos arriba) |
| + hijos, comunes o no, no inválidos, inválidos parciales o totales, con o sin cónyuge, hasta 4 | ciegas 38/38 | 49 sin cónyuge · 104 con cónyuge |
| Renta temporal + renta vitalicia diferida, **causante solo**, 1 a 10 años de diferimiento | ciegas 30/30 y 24/24 | 136 |

Total 435/435 dentro de ±1 UF; 335 exactos a 2 decimales. El fixture es `tests/data/casos_portal.json`.

**Combinaciones.** En renta inmediata se combinan libremente: cónyuge, 0 a 4 hijos, garantía y aumento temporal. En renta
temporal solo existe el causante, sin garantía ni aumento. La relación RVD/RT que ofrece el asistente es siempre 100%
(el motor y el servidor aceptan 50% y 51–99%, pero hoy no hay dónde elegirlos).

## 4. Rangos de entrada

Fuera de estos rangos el sistema **rechaza** la simulación con un mensaje, salvo la fecha (última fila).

| Dato | Rango | Dónde se hace cumplir |
|---|---|---|
| Saldo AFP (UF) | 500 – 100.000 (renta temporal: desde 1.000) | `app/web/routes/simulador.py` |
| Tasa de venta | 0,5% – 7,5% (renta temporal: hasta 8%) | ídem |
| Meses garantizados | 0 – 480 | ídem |
| Años de diferimiento | 0 – 10 (0 = renta inmediata) | ídem |
| Meses de aumento temporal / % de aumento | 0 – 600 / 0 – 100 | ídem |
| Valor UF (opcional) | mayor que 0 y hasta 1.000.000 | ídem |
| Edad del causante | individual 60–100 · con cónyuge 60–92 · con hijos sin cónyuge 62–92 · renta temporal 59–88 | `app/services/simulador_service.py` |
| Cónyuge | uno solo, 46–96 años | ídem |
| Hijos | hasta 4, 0–41 años | ídem y formulario |
| **Fecha de simulación** | validada del 15-oct-2025 al 13-oct-2026 | **no se hace cumplir**: se calcula igual para cualquier fecha (decisión `SIM-RV-V1-VENTANA`) |

## 5. Casos fuera del simulador

**Se rechazan con mensaje:** renta temporal con cónyuge, hijos, garantía o aumento (pendiente #7); cónyuge inválido (#8);
más de 4 hijos; cualquier valor fuera de los rangos de §4.

**No se ofrecen en pantalla:**

| Caso | Situación | Qué haría falta | Pendiente |
|---|---|---|---|
| Bono de reconocimiento | El portal devuelve error de servidor con cualquier bono > 0; no hay un solo valor de cesión observado. El motor lo rechaza. | Una fuente externa (Excel de la aseguradora, tablas de la Superintendencia de Pensiones) o que Penta lo corrija. | #3 |
| Vejez anticipada | El asistente solo ofrece «Vejez edad». El motor la acepta con un aviso; hay un único caso de control. | Campaña ciega de ≥ 24 casos con edades anticipadas. | #4 |
| Invalidez y sobrevivencia como tipo de pensión | No exploradas. | Exploración del portal y campañas. | #9 |
| Padre, madre, conviviente civil, M/P HFNM | No probados. | Campañas por parentesco. | #8 |
| Causante inválido | No existe forma de indicarlo. | Campañas. | #9 |
| Relación RVD/RT distinta de 100% | Soportada por el motor (validada), sin control en el asistente. | Decisión de producto. | — |

**Se calculan, pero sin respaldo (el sistema no avisa al usuario):**

| Caso | Riesgo conocido |
|---|---|
| **Cualquier fecha posterior al 13-oct-2026** (hoy incluida) | El motor emite un aviso interno que no llega a pantalla ni al PDF. Ver §8.5. |
| Causantes de 97 años o más | Error de hasta 0,41 UF. |
| Pareja del mismo sexo, hijo nacido antes de los 16 años del causante | Sin campañas; cada uno podría tener su propia regla. |
| 3 o 4 hijos | Respaldo delgado: 24 casos en total. |
| Cónyuge e hijos con causante de 60–61 años | El código admite 60–92 (rige el rango del cónyuge), pero el fixture con ambos parte en los 62. |
| Causante mujer | 135 de los 435 casos (los hombres, 300). |
| Saldos, tasas o edades en los bordes (pendiente #13) | La precisión se degrada hacia los extremos. |

**Fuera de la ficha PDF** (`docs/SIM_RV_V1_PENDIENTES.md` §5): retiro programado (RP AFP), PGU/BAC/TOTAL, comparativa de
varias opciones, teléfono del ejecutivo, estado civil. Tampoco existen folio correlativo, descarga posterior, línea de
tiempo ni envío por correo (#6, #14).

## 6. Qué entrega el PDF

* Banda con tratamiento (Sr./Sra.) y nombre del lead, «ESTUDIO DE PENSIÓN» y fecha.
* Fila de datos: fecha de nacimiento del causante, «CÓNYUGE: Sí» cuando hay cónyuge, tasa y valor UF (si se informó).
* **Renta inmediata:** Opción I (renta vitalicia inmediata y rescate total) y, solo con aumento temporal, Opción II.
* **Renta temporal:** pensión, meses de diferimiento, renta temporal mensual y equivalentes en pesos si hay valor UF.
* Pie con el ejecutivo y los datos de contacto de TPI, los supuestos y advertencias, y «Versión del modelo» y
  «Código de verificación».

**Supuestos propios de la ficha** (definidos en `docs/specs/SIM_FICHA_PDF_SPEC.md`; no salen del portal):
rescate total = pensión × meses garantizados; valor futuro con **inflación fija de 4%** anual
(`simulador_service.py`); rescate de la Opción II = pensión aumentada × meses del aumento + pensión base × (meses
garantizados − meses del aumento).

**Lo que el PDF no muestra, por decisión del humano (2026-10-19):** el grupo familiar. Solo imprime «CÓNYUGE: Sí»; no
recibe la lista de hijos ni sus datos. Quedan en pantalla (panel de resultado) y en la auditoría.

## 7. Precisión conocida

| Categoría | Casos | Error máximo en pensión (UF) |
|---|---|---|
| Individual | 63 | 0,12 hasta 96 años; 0,41 a los 99 |
| Cónyuge | 24 | 0,12 |
| Individual o cónyuge con garantía o aumento | 59 | 0,01 |
| Hijos | 153 | 0,04 (0,12 con 2 o más hijos inválidos y sin cónyuge) |
| Renta temporal + RVD | 136 | 0,15 (hasta ~0,16 UF con capital de ~3.000 a ~25.000 UF, 6 o más años y Prima/S bajo) |

La tolerancia que se garantiza es ±1 UF. Estas son las cifras medidas, no un compromiso adicional.

## 8. Cómo mantener el simulador vigente

### 8.1 Qué envejece y cuándo hay que actuar

| Qué | Por qué cambia | Dónde está | Disparador |
|---|---|---|---|
| **Tablas de mortalidad** (CB-H-2020, RV-M-2020, B-M-2020, MI-H/M-2020) | La CMF/SP publica tablas nuevas o ajusta los factores de mejoramiento. | `app/simulador_pension/datos/tablas_mortalidad.npz` (se regenera con `scripts/tablas_mortalidad/`) | Publicación nueva, o el portal cambia de tablas. |
| **Factores de mejoramiento** (años 2021–2036) | El archivo solo trae 16 años. Más allá de 2036 el motor repite el factor de 2036. | ídem | Con el tiempo pesa más; ver §8.2. |
| **Constantes empíricas** (`c = −0,4568`, edad +1 mes, κ = 0,2445, tope 60 UF, umbral 3.000 UF) | Se ajustaron al comportamiento del portal en un periodo. | `mortalidad.py`, `renta_diferida.py` | El portal cambia, o la campaña canaria se degrada. |
| **Parámetros legales** (tasa de renta temporal 3,67%, cuota mortuoria 15 UF, pensiones de 60% / 50% / 15% / 11% / 50% adicional, límite de 24 años para hijos) | Cambia la normativa o la práctica de la aseguradora. | `renta_inmediata.py`, `renta_diferida.py` | Cambio normativo o del portal. |
| **Ventana de fechas validada** | Cada mes que pasa se aleja de la última campaña. | `VENTANA_VALIDADA` en `api.py` | Campaña canaria periódica (§8.5). |
| **Tasa de venta** | Cambia con el mercado; la ingresa el ejecutivo. | Formulario | Cada vez que cambie la del portal (§8.4). |
| **Inflación del PDF (4%)** | Supuesto fijo de la ficha. | `simulador_service.py` | Decisión de producto. |
| **Dependencias** (`reportlab`, `numpy`) | Vulnerabilidades y versiones. | `requirements/` | Las revisa el CI (`pip-audit`). |

### 8.2 Actualizar las tablas de mortalidad

**De dónde salen.** Del Excel oficial de la CMF («Tablas de Mortalidad Histórica», una hoja por sexo y tipo), a través de
`scripts/tablas_mortalidad/construir_tablas.py` (en este repositorio). Cada tabla guarda `q(edad)` base 2020 (111 edades) y los factores
de mejoramiento `AA(edad, año)` de 2021 a 2036 (la última columna del Excel se llama «2036\*»). Nombres oficiales:
CB-H-2020 y MI-H-2020 (hombres); RV-M-2020, B-M-2020 y MI-M-2020 (mujeres). El simulador usa el causante de vejez con
CB-H-2020 (hombre) o RV-M-2020 (mujer); el cónyuge y los hijos no inválidos con CB-H-2020 (hombre) o B-M-2020 (mujer); y
los hijos inválidos con MI-H/M-2020 (los títulos de las hojas del Excel y los documentos antiguos las llaman CB-2020, B-2020 y MI-2020).

**Hasta cuándo valen.** La CMF fijó las tablas 2020 con la [Norma de Carácter General N.° 495](https://www.cmfchile.cl/portal/principal/623/w4-article-99359.html)
(24-feb-2023); rigen desde el 1-jul-2023 y reemplazaron a las de 2014. Según las páginas oficiales de la
[Superintendencia de Pensiones](https://www.spensiones.cl/portal/institucional/594/w3-article-15658.html) y de la CMF,
deben usarse por un máximo de 6 años desde esa fecha, así que **toca revisarlas hacia mediados de 2029** (conviene
confirmarlo en el sitio oficial). Al 2026-10-19 no se encontró una serie posterior.

**Dónde están los insumos.** Todo vive en `scripts/tablas_mortalidad/` (desde 2026-10-19):

| Archivo | Para qué sirve |
|---|---|
| `tablas-mortalidad-cmf.xlsx` | Excel de la CMF, conservado sin editar (141.411 bytes, descargado el 13-oct-2026). La CMF publica un archivo del mismo tamaño en [su página de tablas históricas](https://www.cmfchile.cl/portal/principal/623/w4-article-99359.html). |
| `procedencia.json` | Fuente, norma, fecha, tamaño y `sha256` del Excel, y las verificaciones ya hechas. |
| `construir_tablas.py` | Lee el Excel y escribe `app/simulador_pension/datos/tablas_mortalidad.npz`. |
| `README.md` | Resumen de esta sección, con los comandos. |

El script viene de la investigación (`REA\simulador_pension\scripts\construir_tablas.py`) con tres cambios: escribe en
este repositorio, valida los encabezados del Excel antes de leer (si la CMF reordena el archivo o agrega series, falla con
un mensaje claro) y tiene el modo `--verificar`. Con él, el `.npz` que ya usaba el motor se reconstruye idéntico, en los 12
arreglos. La copia original del Excel sigue en el workspace de REA
(`homologacion_simulador\entrega-2026-10-13-v1\investigacion\ejecucion-vejez-edad`).

**Comandos** (desde la raíz del repositorio):

```bash
# Comprobar que el .npz del motor coincide con el Excel del repo (no escribe nada)
python scripts/tablas_mortalidad/construir_tablas.py --verificar

# Regenerar el .npz desde el Excel del repo, o desde uno nuevo
python scripts/tablas_mortalidad/construir_tablas.py
python scripts/tablas_mortalidad/construir_tablas.py ruta/al/excel-nuevo.xlsx
```

**Qué protege el CI.** La prueba `tests/unit/test_tablas_mortalidad.py` falla si el Excel deja de coincidir con
`procedencia.json`, si el `.npz` deja de reconstruirse desde el Excel o si cambia la estructura de las tablas. Así nadie
puede cambiar el Excel o el `.npz` por separado sin que se note.

**Qué ya se comprobó** (investigación del 13-oct-2026): se compararon 3.636 valores (CB-H-2020 en las edades 0–110 y
RV-M-2020 en las 20–110) contra el módulo de la SP en Stata y coinciden exactamente. El archivo de la SP trae además las
edades femeninas 0–19, que el Excel de la CMF no tiene; por eso la tabla RV-M-2020 del simulador parte en la edad 20
(el simulador no usa esas edades). Esa comparación no prueba cuál de las dos fuentes usa el portal.

**Una convención sin verificar.** Para los años posteriores a 2036 el motor repite el factor de la columna «2036\*». Es la
convención del código exploratorio; la propia investigación dejó pendiente verificarla contra la documentación oficial.
Pesa más a medida que pasa el tiempo, porque una parte mayor del horizonte cae después de 2036.

**Procedimiento:**

1. Descargar el Excel nuevo desde la CMF y contrastarlo con los archivos de la SP.
2. Reemplazar `scripts/tablas_mortalidad/tablas-mortalidad-cmf.xlsx` y **actualizar `procedencia.json`** (fuente, norma,
   fecha, bytes y `sha256`; el comando para calcularlo está en el README de la carpeta).
3. Regenerar el `.npz` con `construir_tablas.py` y comprobar con `--verificar`. Si el Excel nuevo cambia de estructura, el
   script se detiene con un mensaje claro: ajustar entonces `HOJAS`, `SERIE` y las constantes del script.
4. **Volver a contrastar con el portal.** Las constantes empíricas se ajustaron con las tablas 2020; con tablas nuevas
   pueden dejar de calzar. Hacer una campaña ciega de ≥ 30 casos (§8.5) y regenerar el fixture, porque el actual son
   respuestas del portal con las tablas de entonces.
5. Ejecutar la regresión (§8.7). Criterio: 100% dentro de ±1 UF y sin degradar los umbrales por categoría.
6. **Subir `__version__`** en `app/simulador_pension/__init__.py`. La versión forma parte del código de verificación y se
   imprime en el PDF; así un PDF antiguo se puede reproducir con la versión de su fecha.
7. Actualizar `SIM_RV_V1_MODELO.md` (§4, precisión), `SIM_RV_V1_PENDIENTES.md`, CHANGELOG y BITACORA.

### 8.3 Constantes empíricas y legales

Las empíricas están marcadas *(empírica)* en `SIM_RV_V1_MODELO.md`. No se pueden verificar contra una norma, solo contra el
portal: si el portal cambia, la forma de enterarse es la campaña canaria. Si la causa es normativa (por ejemplo, otro porcentaje
de pensión de sobrevivencia), se cambia la constante en `renta_inmediata.py` o `renta_diferida.py`, se reajusta la regresión y se
sube `__version__`. Los rangos de §4 están repetidos en `api.py`, `simulador_service.py` y `simulador.py`: al ampliarlos hay
que cambiar los tres y sus pruebas.

### 8.4 Tasa de venta y valor UF

* Mientras no exista la tabla `tpi.tasas_venta` (migración clase D, pendiente #2), definir **quién informa la tasa vigente a
  los ejecutivos y con qué frecuencia**. Una tasa desactualizada produce una pensión desactualizada sin ningún aviso.
* El valor UF no se obtiene de ninguna fuente (pendiente #5): lo escribe el ejecutivo o se omite.

### 8.5 Ventana de fechas y campaña canaria

La ventana validada terminó el **13-oct-2026**. Desde entonces **toda simulación se calcula fuera del periodo respaldado**:
el motor emite un aviso interno (`warnings.warn`) que no llega a pantalla ni al PDF. Es una decisión consciente
(`SIM-RV-V1-VENTANA`, 2026-10-14) y deja de ser bloqueante, pero requiere la campaña canaria periódica. No encontré ninguna
programada.

**Qué es.** Una tanda pequeña de simulaciones con datos ficticios que se ejecutan en el portal de Penta y se comparan con
lo que el motor había predicho antes de consultar. Si siguen coincidiendo dentro de ±1 UF, el modelo sigue vigente; si no,
algo cambió en el portal (tablas, tasas o reglas). Se llama «canaria» porque avisa de un cambio antes de que lo note un
cliente.

**Qué hace falta hoy.**

* Una persona con credenciales del portal de ejecutivos: el inicio de sesión no se automatiza.
* Chrome con depuración remota (`127.0.0.1:9222`) y la herramienta REA (`rea-agents`, Node) de
  `C:\desarrollos\REA\bloque_a\herramientas`.
* Los scripts de `C:\desarrollos\REA\bloque_a`: `crear_etapaNN.py` genera los casos con una semilla fija, **congela las
  predicciones y su hash antes de consultar**, y `campana.py` los ejecuta en el portal.
* Unos 40 minutos por campaña de ~30 casos (≈ 1 minuto por caso). Mensual, son unas 7 horas al año (estimación).

**Qué se compara.** `PensionMensualEstimada` del portal contra el motor. Criterio: 100% dentro de ±1 UF y sin degradar los
umbrales por categoría. La tasa de venta de cada caso se toma de la respuesta del portal (`TasaVenta`).

**Cobertura sugerida (propuesta, no medida):** unos 8 casos de causante individual, 6 con cónyuge, 8 con hijos y 8 de renta
temporal, con fechas repartidas desde el 13-oct-2026 hasta hoy. El portal solo acepta fechas hasta hoy y hasta un año
atrás, así que una campaña no puede validar fechas futuras.

**Qué hacer con el resultado.**

* Todo dentro de ±1 UF: actualizar `VENTANA_VALIDADA` en `api.py` y registrar la campaña en la bitácora.
* Fallos aislados: revisar el caso y su categoría antes de tocar el motor.
* Degradación general: sospechar de las tablas, de la tasa de renta temporal o de las constantes del portal (§8.2, §8.3).

**Fragilidades de la herramienta actual** (es código de investigación): usa rutas fijas (`campana.py` deja los resultados
crudos en la carpeta temporal de una sesión anterior de Claude y lee plantillas de `entrega-2026-10-13-v1`) y cada
`crear_etapaNN.py` depende de motores de investigación de `bloque_a`. **Recomendación:** una tarea que consolide todo en un
único script de campaña canaria, con rutas por parámetro, casos repartidos por categoría y puntuación automática.

### 8.6 Revalidar con el portal (resumen)

Detalle en `docs/SIM_RV_V1_PENDIENTES.md` §3. Al terminar una campaña: cerrar Chrome y borrar el perfil temporal y las
capturas crudas, porque contienen datos de la cuenta. Tras regenerar el fixture con `scripts/generar_fixture.py`, puntuar
con `scripts/informe_regresion.py`. Esos dos scripts están en `C:\desarrollos\REA\simulador_pension`.

### 8.7 Verificar tras cualquier cambio

```bash
python -m pytest tests/unit/test_sim_rv_regresion_portal.py tests/unit/test_sim_rv_validacion.py tests/unit/test_sim_rv_ventana.py tests/unit/test_tablas_mortalidad.py -q
```

Hoy: 63 pruebas en verde. La regresión recalcula los 435 casos del fixture y exige ±1 UF; la de tablas comprueba que el `.npz` se reconstruye desde el Excel versionado (§8.2). Además existen pruebas del PDF
(`test_sim_rv_pdf.py`), del código de verificación, de la auditoría y del flujo web
(`tests/unit/test_sim_rv_web.py`, `tests/integration/test_sim_rv_web.py`). La cobertura mínima del proyecto es 85%.

### 8.8 Cambiar el motor dentro del Harness

`app/simulador_pension/**` es un módulo puro (sin I/O ni importaciones del resto de `app`). La tarea del asistente de 3
pasos lo prohibía expresamente en sus restricciones. Un cambio de tablas o constantes necesita una tarea con alcance
explícito sobre esa ruta, la regresión de arriba como criterio de aceptación automático y una validación humana con casos
reales en DEV.

### 8.9 Calendario sugerido

| Cuándo | Qué |
|---|---|
| Cada mes | Campaña canaria (≥ 30 casos ciegos) y actualizar `VENTANA_VALIDADA`. |
| Cada cambio de tasa del portal | Informar la tasa nueva a los ejecutivos. |
| Cada release que toque el simulador | Las pruebas de §8.7. |
| Cuando la CMF/SP publique tablas | §8.2 completo. |
| Cada trimestre | Revisar el estado de los pendientes #2, #3 y #4, y si la CMF/SP publicó tablas nuevas (§8.2). |
| Hacia mediados de 2029 | Fin del plazo de uso de las tablas 2020 según el sitio oficial: tener las nuevas incorporadas (§8.2). |

## 9. Observaciones de esta revisión

Hallazgos al revisar el código; ninguno bloquea el uso actual.

1. **La ventana de fechas ya venció y el usuario no lo sabe** (§8.5).
2. **El PDF no lista el grupo familiar** (§6). Decisión del humano (2026-10-19): se mantiene así; no se agrega. Se anota
   para que quien lea un PDF sepa que la pensión depende de un grupo familiar que el documento no detalla.
3. **Rango de edad con cónyuge e hijos:** el código aplica 60–92 y la evidencia empieza en 62 (§5).
4. **El script de tablas y el Excel de la CMF estaban fuera del repositorio.** Resuelto el 2026-10-19: ahora están en
   `scripts/tablas_mortalidad/` y el CI comprueba su coherencia con el `.npz` (§8.2).
5. **Opción II del PDF con aumento mayor que la garantía:** la fórmula de la ficha resta
   `pensión base × (garantía − aumento)`, que se vuelve negativo si el aumento supera a la garantía. Es lo que define la
   especificación; conviene confirmar con producto que ese es el valor que se quiere mostrar.
6. **Renta temporal desde los 59 años:** el código admite 59–88; el fixture de renta temporal parte en los 60 con la edad en
   meses del motor.
7. **El asistente no expone la relación RVD/RT** (queda en 100%) aunque el motor la valida (§3).

## 10. Referencias

* `docs/SIM_RV_V1_MODELO.md`: ecuaciones, constantes y precisión.
* `docs/SIM_RV_V1_PENDIENTES.md`: lo que falta, su estado y cómo retomarlo.
* `docs/SIM_RV_V1_REQUIREMENTS_MATRIX.md`: matriz de requisitos de la V1.
* `docs/specs/SIM_WIZARD_SPEC.md` y `docs/specs/SIM_FICHA_PDF_SPEC.md`: pantallas y ficha PDF.
* `app/simulador_pension/` (motor), `app/services/simulador_service.py`, `app/web/routes/simulador.py`.
* `scripts/tablas_mortalidad/`: Excel de la CMF, procedencia y script que construye las tablas de mortalidad.
* Paquete de referencia (investigación, campañas y scripts): `C:\desarrollos\REA\simulador_pension`.
