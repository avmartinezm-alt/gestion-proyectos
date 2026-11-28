# Plan técnico: Datamart Denuncias SJL 2025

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
2. `validacion.py`: revisar encabezados, valores enteros, año 2025, meses, UBIGEO y
   duplicados; reportar todas las filas erróneas.
3. `staging.py`: persistir solo lotes completos válidos, ignorando columnas opcionales.
4. `etl.py`: aplicar `UBIGEO_OBJETIVO` desde `config.py`, crear/reutilizar dimensiones y
   hacer upsert del hecho por su clave compuesta.
5. `kpis.py`: consultar totales, doce meses, porcentajes por modalidad y máximos desde
   MySQL; error explícito ante meses ausentes.
6. `proceso.js`: mostrar Fuente → Staging → ETL → DataMart y revelar el dashboard después
   de que ETL y consulta de KPI terminen correctamente.

## Endpoints

| Método | Ruta | Uso |
|---|---|---|
| POST | `/upload` | Recibir y guardar temporalmente el CSV |
| POST | `/validate` | Validar completo y persistir staging solo si es válido |
| POST | `/etl` | Upsert mensual y devolver insertadas/actualizadas/descartadas |
| GET | `/kpis` | Resumen mensual desde el modelo persistido |
| GET | `/dashboard` | Mismo contrato para los gráficos |

Chart.js presenta total, tendencia mensual y modalidad. No se incluyen gráficos por hora o
sector ni valores de muestra.
