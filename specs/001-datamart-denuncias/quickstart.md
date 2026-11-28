# Guía rápida: estadísticas mensuales multi-año

1. Crear un entorno Python e instalar `backend/requirements.txt`.
2. Completar `backend/.env` con las credenciales MySQL; conservar
   `DB_NAME=datamart_sjl_2025`.
3. Crear la base y tablas ejecutando en MySQL Workbench, en este orden:
   `backend/sql/000_create_database.sql`, `001_staging.sql` y
   `002_modelo_mensual.sql`.
4. Iniciar FastAPI desde `backend/`:
   `python -m uvicorn app.main:app --reload`.
5. Abrir `http://127.0.0.1:8000/` y cargar un CSV UTF-8 separado por comas.

La cabecera debe incluir:

```text
ANIO_REGISTRO,MES_REGISTRO,DIST_HECHO,UBIGEO_HECHO,P_MODALIDADES,cantidad
```

`ANIO_REGISTRO` debe ser entero entre 2000 y el año actual. Antes de validar, se filtran
las filas al UBIGEO `150132`, configurado en `backend/app/config.py`; las filas restantes
se validan por año, mes, UBIGEO y modalidad. El proceso informa cuántas filas fueron
descartadas y cuántas quedaron. Solo estas últimas pueden guardarse en staging.
La carga puede incluir varios años y meses; el dashboard presenta en orden cronológico
los meses cargados, sin inventar puntos para los que no haya datos.

## Comprobaciones

- Los errores en filas del UBIGEO seleccionado (año fuera de rango o no entero, mes fuera
  de rango, cantidad inválida, UBIGEO vacío o combinación repetida) se devuelven con fila
  y motivo; no se guarda ninguna fila si hay errores.
- Los errores y duplicados de otros UBIGEO se descartan antes de validar; no se suman ni se
  eliminan duplicados dentro del UBIGEO seleccionado.
- Columnas opcionales `DPTO_HECHO_NEW` y `PROV_HECHO` no se muestran ni se persisten.
- Después de staging, ejecutar ETL desde el flujo web y confirmar los recuentos insertados,
  actualizados y descartados.
- Repetir un lote no aumenta el número de hechos; las claves existentes se actualizan.
  Cargar otro año conserva los hechos anteriores y asigna un `id_tiempo` distinto para
  cada par año-mes.
- El selector permite ver todos los años o filtrar un año; los totales y modalidades
  responden al filtro, mientras la tendencia siempre muestra todos los años y resalta el
  año seleccionado.
- El rango mostrado se calcula a partir de los años cargados. Si faltan los datos
  requeridos o falla la base, se muestra un error en vez de completar con valores de
  respaldo.
