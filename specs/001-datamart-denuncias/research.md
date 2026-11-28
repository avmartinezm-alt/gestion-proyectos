# Decisiones técnicas: modelo mensual

## Base de datos separada

- **Decisión**: usar `datamart_sjl_2025` y dejar `datamart2` intacta.
- **Motivo**: el modelo anterior contiene hechos individuales y dimensiones incompatibles
  con el nuevo grano mensual.

## Grano e integridad

- **Decisión**: considerar duplicada una combinación de año, mes, UBIGEO y modalidad.
- **Motivo**: una fila fuente representa una agregación mensual de esa clave.
- **Decisión**: rechazar cualquier fila cuyo año no sea 2025.
- **Motivo**: los indicadores y el texto de la interfaz se limitan explícitamente a 2025.
- **Decisión**: validar el CSV completo antes de insertar staging.
- **Motivo**: un error no debe dejar un lote parcialmente persistido.

## Filtro e idempotencia

- **Decisión**: mantener `UBIGEO_OBJETIVO` en `backend/app/config.py`, con el valor
  inicial `150132`.
- **Motivo**: cambiar la ubicación no requiere modificar la lógica ETL.
- **Decisión**: usar la clave primaria compuesta del hecho para insertar o actualizar.
- **Motivo**: repetir o volver a cargar un mes no crea una fila duplicada; el ETL informa
  inserciones, actualizaciones y filas descartadas por el filtro.

## Datos faltantes

- **Decisión**: exigir datos para los doce meses antes de entregar la tendencia; los
  meses ausentes y los errores de base se devuelven explícitamente.
- **Motivo**: no inventar ceros ni valores de respaldo para los gráficos.

## Configuración

Las credenciales permanecen en `backend/.env`; el nombre de la base nueva es
`datamart_sjl_2025`. Los scripts SQL crean el esquema mensual de forma idempotente.
