# Decisiones técnicas: modelo mensual multi-año

## Base de datos separada

- **Decisión**: usar `datamart_sjl_2025` y dejar `datamart2` intacta.
- **Motivo**: el modelo anterior contiene hechos individuales y dimensiones incompatibles
  con el nuevo grano mensual.

## Grano e integridad

- **Decisión**: considerar duplicada una combinación de año, mes, UBIGEO y modalidad.
- **Motivo**: una fila fuente representa una agregación mensual de esa clave.
  Los nombres de distrito no son únicos entre departamentos.
- **Decisión**: aceptar años enteros entre 2000 y el año actual.
- **Motivo**: la aplicación puede integrar datos mensuales de varios años.
- **Decisión**: validar el CSV completo antes de insertar staging.
- **Motivo**: un error no debe dejar un lote parcialmente persistido.
- **Decisión**: filtrar primero las filas cuyo UBIGEO no coincide con
  `UBIGEO_OBJETIVO`; validar y guardar solo las filas retenidas.
- **Motivo**: la fuente contiene varios distritos, y duplicados externos al UBIGEO objetivo
  no deben invalidar la carga.
- **Decisión**: reportar todas las filas duplicadas dentro del UBIGEO objetivo; nunca
  sumar ni descartar duplicados automáticamente.
- **Decisión**: identificar el tiempo con `anio * 100 + mes` y mantener unicidad por
  `(anio, mes)`.
- **Motivo**: el mismo mes de años distintos debe generar claves de tiempo diferentes.

## Filtro e idempotencia

- **Decisión**: mantener `UBIGEO_OBJETIVO` en `backend/app/config.py`, con el valor
  inicial `150132`.
- **Motivo**: cambiar la ubicación no requiere modificar la lógica ETL.
- **Decisión**: usar la clave primaria compuesta del hecho para insertar o actualizar.
- **Motivo**: repetir o volver a cargar un mes no crea una fila duplicada; el ETL informa
  inserciones, actualizaciones y filas descartadas por el filtro.

## Datos faltantes

- **Decisión**: construir la tendencia con todos los meses cargados, en orden por año y
  mes; no sintetizar puntos ausentes.
- **Motivo**: no inventar ceros ni valores de respaldo para los gráficos.

## Configuración

Las credenciales permanecen en `backend/.env`; el nombre de la base configurada sigue
siendo `datamart_sjl_2025`. Los scripts SQL crean el esquema mensual de forma idempotente.
