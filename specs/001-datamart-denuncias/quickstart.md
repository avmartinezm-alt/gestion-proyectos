# Guía rápida: estadísticas mensuales 2025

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

Cada año/mes/UBIGEO/modalidad debe aparecer una sola vez. Para mostrar la tendencia
completa, la carga debe proporcionar los doce meses de 2025 para la ubicación configurada.
El filtro inicial `150132` está definido en `backend/app/config.py`; las filas de otros
UBIGEO se validan, quedan en staging y se cuentan como descartadas por ETL.

## Comprobaciones

- Una fila no entera, mes fuera de rango, año distinto de 2025, UBIGEO vacío o clave
  repetida devuelve errores con fila y no se guarda en staging.
- Columnas opcionales `DPTO_HECHO_NEW` y `PROV_HECHO` no se muestran ni se persisten.
- Después de staging, ejecutar ETL desde el flujo web y confirmar los recuentos insertados,
  actualizados y descartados.
- Repetir un lote no aumenta el número de hechos; las claves existentes se actualizan.
- Confirmar los KPI contra `fact_denuncia_mensual`; el dashboard muestra tres gráficos y
  los resúmenes de total, modalidad principal y mes máximo.
- Si faltan meses, no hay datos o falla la base, se muestra un error en vez de completar
  datos con valores de respaldo.
