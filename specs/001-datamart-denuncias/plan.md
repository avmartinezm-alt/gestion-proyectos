# Plan técnico: Datamart Denuncias SJL

## Stack y almacenamiento

Python 3, FastAPI, MySQL, pandas, SQLAlchemy/PyMySQL y HTML/JavaScript con Chart.js.
Las credenciales se leen de `backend/.env`. El modelo mensual vive en la base nueva
`datamart_sjl_2025`; `datamart2` no se altera.

## Módulos

```text
backend/
├── .env.example
├── sql/
│   ├── 000_create_database.sql
│   ├── 001_staging.sql
│   └── 002_modelo_mensual.sql
├── app/
│   ├── config.py
│   ├── database.py
│   ├── api/routes.py
│   └── services/
│       ├── carga.py
│       ├── validacion.py
│       ├── staging.py
│       ├── etl.py
│       └── kpis.py
└── tests/
    ├── test_validacion.py
    ├── test_api.py
    ├── test_etl.py
    └── test_kpis.py

frontend/
├── index.html
├── css/styles.css
└── js/
    ├── api.js
    ├── proceso.js
    └── dashboard.js
```

## Etapas y reglas

1. `carga.py`: leer CSV UTF-8/comas y asignar SHA-256 al lote.
2. `staging.py` y `routes.py`: filtrar por `UBIGEO_OBJETIVO` antes de validar, informar
   descartadas y retenidas, y conservar las líneas originales.
3. `validacion.py`: revisar encabezados, año entre 2000 y el actual, meses y cantidades;
   rechazar duplicados por año, mes, UBIGEO y modalidad con todos los errores por fila.
4. `staging.py`: persistir solo lotes completos válidos y filtrados, ignorando columnas
   opcionales.
5. `etl.py`: crear/reutilizar dimensiones y hacer upsert del hecho por su clave compuesta.
6. `kpis.py`: consultar totales generales y anuales, tendencia mensual multi-año,
   porcentajes por modalidad y máximos desde MySQL; error explícito ante datos ausentes.
7. `proceso.js`: mostrar Fuente → Staging → ETL → DataMart y revelar el dashboard después
   de que ETL y consulta de KPI terminen correctamente.

## Endpoints

| Método | Ruta | Uso |
|---|---|---|
| POST | `/upload` | Recibir y guardar temporalmente el CSV |
| POST | `/validate` | Filtrar UBIGEO, validar completo y persistir solo si es válido |
| POST | `/etl` | Upsert mensual y devolver insertadas/actualizadas/descartadas |
| GET | `/kpis` | Resumen mensual multi-año; filtro opcional `anio` |
| GET | `/dashboard` | Mismos datos para los gráficos; filtro opcional `anio` |

Chart.js presenta totales por año, tendencia cronológica de todos los meses cargados y
modalidades según el año seleccionado. No se incluyen gráficos por hora o sector ni
valores de muestra.
