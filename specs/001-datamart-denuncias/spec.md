# Especificación: Datamart Denuncias SJL

**Estado**: Implementación del modelo mensual  
**Alcance**: Evolución de la aplicación existente; no es un proyecto nuevo.

## Fuente y flujo

El usuario carga un CSV UTF-8 separado por comas. Cada fila representa la cantidad
mensual de denuncias por distrito y modalidad. El proceso visual conserva las etapas
**Fuente → Staging → ETL → DataMart**.

Columnas obligatorias:

- `ANIO_REGISTRO`
- `MES_REGISTRO`
- `DIST_HECHO`
- `UBIGEO_HECHO`
- `P_MODALIDADES`
- `cantidad`

`DPTO_HECHO_NEW` y `PROV_HECHO` son opcionales y se ignoran.

## Filtro, validación y staging

- Antes de validar, se conservan solo las filas cuyo `UBIGEO_HECHO` coincide con
  `UBIGEO_OBJETIVO` (`150132` por defecto).
- Se informa cuántas filas se descartaron y cuántas quedaron para validar.
- Deben existir todas las columnas obligatorias en el archivo.
- `ANIO_REGISTRO` debe ser entero entre 2000 y el año actual, inclusive.
- `MES_REGISTRO` debe ser entero entre 1 y 12.
- `cantidad` debe ser entero mayor o igual a cero.
- `UBIGEO_HECHO` no puede estar vacío.
- No se permiten combinaciones repetidas de año, mes, UBIGEO y modalidad entre las filas
  filtradas.
- Se muestran todos los errores con número de fila y motivo; cualquier error impide
  guardar todas las filas en staging.

## Filtro e integración

- El UBIGEO objetivo por defecto es `150132`, definido en un único lugar en
  `backend/app/config.py`.
- Las filas que no coinciden con el filtro se descartan antes de validación y no se guardan
  en staging.
- `dim_tiempo` contiene una fila por combinación año-mes cargada; `id_tiempo` deriva de
  ambos valores para que meses de años distintos no colisionen.
- El ETL inserta o actualiza el hecho usando la clave compuesta de tiempo, ubicación y
  modalidad. Cargar otro año conserva los hechos ya integrados.
- El nuevo esquema se aloja en `datamart_sjl_2025`; la base anterior no se modifica.

## Modelo mensual y KPIs

El modelo estrella contiene `dim_tiempo`, `dim_ubicacion`, `dim_modalidad` y
`fact_denuncia_mensual`. Los KPI se calculan exclusivamente desde esas tablas:

- total general y total por año;
- tendencia mensual cronológica de todos los meses cargados, identificando el año en cada
  punto;
- total y porcentaje por modalidad, general o filtrado por año;
- modalidad principal y mes con más denuncias, para el filtro seleccionado y en general;
- año con más denuncias.

El dashboard permite seleccionar un año o todos los años. El rango visible se calcula
desde los años presentes en la base de datos. Si falta información necesaria o no hay
datos para calcular los indicadores, la API responde con error explícito, sin completar
valores artificialmente.

## Interfaz

La interfaz mantiene el aviso de datos agregados ficticios, el flujo visual
Fuente → Staging → ETL → DataMart y los recuentos insertados, actualizados y descartados
por el filtro. Los indicadores solo se consultan después de que termina el ETL.
La tendencia siempre muestra todos los años cargados y resalta el año seleccionado;
los gráficos de modalidad reflejan el filtro actual. No muestra gráficos por hora ni por
sector.

## Fuera de alcance

Autenticación, multiusuario, mapas reales y despliegue en la nube.
