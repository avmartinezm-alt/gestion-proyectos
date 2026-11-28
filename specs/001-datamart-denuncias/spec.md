# Especificación: Datamart Denuncias SJL 2025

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

## Validación y staging

- Deben existir todas las columnas obligatorias.
- `ANIO_REGISTRO` debe ser entero y tener el valor 2025.
- `MES_REGISTRO` debe ser entero entre 1 y 12.
- `cantidad` debe ser entero mayor o igual a cero.
- `UBIGEO_HECHO` no puede estar vacío.
- No se permiten combinaciones repetidas de año, mes, UBIGEO y modalidad.
- Se muestran todos los errores con número de fila y motivo; cualquier error impide
  guardar todas las filas en staging.

## Filtro e integración

- El UBIGEO objetivo por defecto es `150132`, definido en un único lugar en
  `backend/app/config.py`.
- Las filas que no coinciden con el filtro permanecen auditables en staging, pero no se
  integran. La respuesta ETL informa cuántas se descartaron.
- El ETL inserta o actualiza el hecho usando la clave compuesta de tiempo, ubicación y
  modalidad. Repetir una carga no crea hechos duplicados.
- El nuevo esquema se aloja en `datamart_sjl_2025`; la base anterior no se modifica.

## Modelo mensual y KPIs

El modelo estrella contiene `dim_tiempo`, `dim_ubicacion`, `dim_modalidad` y
`fact_denuncia_mensual`. Los KPI se calculan exclusivamente desde esas tablas:

- total de denuncias;
- total por cada uno de los doce meses de 2025;
- total y porcentaje sobre el total por modalidad;
- modalidad principal;
- mes con más denuncias.

Si falta un mes o no hay datos para calcular los indicadores, la API responde con error
explícito, sin completar valores artificialmente.

## Interfaz

La interfaz muestra estadísticas agregadas ficticias de práctica del año 2025, el flujo
Fuente → Staging → ETL → DataMart y los recuentos insertados, actualizados y descartados
por el filtro. Los indicadores solo se consultan después de que termina el ETL.
El dashboard presenta el total, la tendencia mensual y la distribución por modalidad;
no muestra gráficos por hora ni por sector.

## Fuera de alcance

Autenticación, multiusuario, mapas reales y despliegue en la nube.
