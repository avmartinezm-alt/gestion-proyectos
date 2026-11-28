# Implementation Plan: Datamart de Denuncias SJL

**Branch**: `001-datamart-denuncias` | **Date**: 2026-11-28 | **Spec**: [spec.md](spec.md)

## Summary

Crear una aplicación web local con back-end FastAPI y front-end HTML/JavaScript.
El back-end leerá CSV, validará filas, guardará staging en MySQL, cargará el modelo
estrella con una estrategia idempotente y calculará KPIs. El front-end mostrará carga,
errores, vista previa y cinco gráficos Chart.js. Los datos se anunciarán como ficticios.

## Technical Context

**Language/Version**: Python 3.11 o superior.

**Primary Dependencies**: FastAPI, Uvicorn, pandas, SQLAlchemy 2.x con PyMySQL,
python-dotenv, python-multipart y Chart.js; pytest e HTTPX para pruebas.

**Storage**: MySQL, base `datamart2`, tablas analíticas existentes y staging nuevo.

**Testing**: pruebas unitarias de validación y transformación, pruebas de API y pruebas
de integración con MySQL.

**Target Platform**: Navegador web y servicio local.

**Project Type**: Aplicación web con back-end y front-end separados conceptualmente.

**Performance Goals**: Archivos personales pequeños; varios miles de filas sin bloquear
indefinidamente la interfaz.

**Constraints**:
- Sin autenticación, multitenencia, mapas reales ni despliegue en nube.
- Credenciales únicamente en `.env`, excluido del repositorio.
- Ningún dato de respaldo en el dashboard.
- Comentarios y mensajes visibles en español.
- Ejecuciones repetidas sin duplicados.

**Scale/Scope**: Uso personal de aprendizaje con un usuario y volumen limitado.

## Constitution Check

*GATE: Cumple antes de diseño y se revalida después.*

- Alcance personal y no productivo: cumple.
- Datos ficticios visibles: el front-end mostrará un aviso persistente.
- Stack constitucional: Python, FastAPI, MySQL, pandas, SQLAlchemy/PyMySQL y
  HTML/JavaScript con Chart.js cumplen.
- `.env`: las credenciales se leerán desde variables de entorno.
- Sin datos simulados de respaldo: los KPI mostrarán error ante fallos o ausencia.
- Etapas separadas: carga, validación, staging, ETL, KPI y dashboard tendrán módulos propios.
- Idempotencia: claves únicas y reutilización de dimensiones evitarán duplicados.
- Español: contratos de error y contenido de interfaz estarán en español.

## Project Structure

### Documentation (this feature)

```text
specs/001-datamart-denuncias/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── openapi.md
└── tasks.md
```

### Source Code (repository root)

```text
backend/
├── .env.example
├── requirements.txt
├── sql/
│   ├── 001_staging.sql
│   └── 002_etl_origen.sql
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models/
│   │   └── entities.py
│   ├── services/
│   │   ├── carga.py
│   │   ├── validacion.py
│   │   ├── staging.py
│   │   ├── etl.py
│   │   └── kpis.py
│   └── api/
│       └── routes.py
└── tests/
    ├── test_validacion.py
    ├── test_etl.py
    └── test_api.py

frontend/
├── index.html
├── css/
│   └── styles.css
└── js/
    ├── carga.js
    ├── dashboard.js
    └── api.js
```

**Structure Decision**: Separar back-end y front-end hace explícitas las responsabilidades,
permite probar validación y ETL sin navegador y mantiene HTML/JavaScript simple.

## Endpoints propuestos

| Método | Ruta | Responsabilidad |
|---|---|---|
| POST | `/upload` | Recibir el CSV y devolver una vista previa inicial |
| POST | `/validate` | Ejecutar todas las reglas sobre las filas cargadas |
| POST | `/etl` | Leer staging válido e integrar dimensiones/hechos |
| GET | `/kpis` | Obtener los cinco KPI consolidados |
| GET | `/dashboard` | Servir el contrato de datos para los cinco gráficos |

Separar `/upload` y `/validate` distingue lectura del archivo y reglas de calidad.
`/dashboard` puede reutilizar `/kpis` internamente. No se crearán rutas de autenticación.

## Esquema SQL de staging

Se crea una tabla nueva porque las cuatro tablas analíticas ya existen:

```sql
CREATE TABLE IF NOT EXISTS staging_denuncias (
    staging_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    lote_id CHAR(64) NOT NULL,
    fila_csv INT UNSIGNED NOT NULL,
    fecha DATE NOT NULL,
    sector VARCHAR(150) NOT NULL,
    tipo_delito VARCHAR(150) NOT NULL,
    hora TINYINT UNSIGNED NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'VALIDO',
    fecha_carga DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (staging_id),
    UNIQUE KEY uq_staging_lote_fila (lote_id, fila_csv),
    CONSTRAINT ck_staging_hora CHECK (hora BETWEEN 0 AND 23),
    CONSTRAINT ck_staging_estado CHECK (estado IN ('VALIDO', 'CARGADO'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

`lote_id` será el SHA-256 del archivo original, por lo que volver a subir exactamente el
mismo CSV identifica el mismo lote. `fila_csv` comienza en 1 para la primera fila después de
la cabecera. No se persiste staging si una fila falla.

El DDL recibido mediante `SHOW CREATE TABLE` confirma que
`dim_tiempo.id_tiempo` es `INT` no autoincremental; `dim_ubicacion.id_ubicacion` y
`dim_tipo_delito.id_tipo_delito` son `VARCHAR(20)`; y `fact_denuncia.id_denuncia` es
`INT AUTO_INCREMENT`, con claves foráneas existentes a las tres dimensiones. Las
dimensiones deben consultarse por fecha, sector y categoría antes de insertar, y sus IDs
generados no deben colisionar.

Como `fact_denuncia` no contiene identidad de lote/fila, la idempotencia requiere la tabla
auxiliar `etl_denuncia_origen`, descrita en `data-model.md`, con clave primaria
`(lote_id, fila_csv)` y FK a `fact_denuncia.id_denuncia`. No se altera el modelo estrella
existente.

## Reglas y transformaciones

| Regla o transformación | Módulo |
|---|---|
| Lectura de CSV y cabecera | `carga.py` |
| Presencia de FECHA, SECTOR, TIPO_DELITO y HORA | `validacion.py` |
| FECHA con formato exacto AAAA-MM-DD | `validacion.py` |
| HORA entera entre 0 y 23 | `validacion.py` |
| SECTOR y TIPO_DELITO no vacíos | `validacion.py` |
| Error con número de fila y problema | `validacion.py` y respuesta de API |
| Inserción de lotes válidos | `staging.py` |
| Fecha a año, mes y día | `etl.py` |
| Trim de sector y tipo | `etl.py` |
| Reutilización o inserción de dimensiones | `etl.py` |
| Inserción idempotente del hecho | `etl.py` |
| KPI por total, sector, tipo, mes y hora | `kpis.py` |
| Lectura exclusiva de base persistida | `kpis.py` y `dashboard.js` |

## Orden de implementación

1. Crear configuración `.env`, conexión SQLAlchemy y estructura de carpetas.
2. Implementar carga CSV y lectura segura.
3. Implementar reglas de validación y errores por número de fila.
4. Crear staging y persistir solo lotes completamente válidos.
5. Implementar dimensiones, hechos, transacción y claves idempotentes.
6. Implementar consultas KPI desde las tablas persistidas.
7. Crear front-end de carga, vista previa y errores.
8. Crear los cinco gráficos Chart.js.
9. Ejecutar pruebas unitarias, API e integración.

Dependencias: validación depende de carga; staging depende de validación; ETL depende de
staging; KPI depende del ETL; dashboard depende de KPI y HTML/JavaScript.

## Paquetes para `requirements.txt`

| Paquete | Versión | Motivo |
|---|---:|---|
| fastapi | 0.115.12 | API web del proyecto |
| uvicorn | 0.34.2 | Servidor ASGI local |
| pandas | 2.2.3 | Lectura y transformación del CSV |
| SQLAlchemy | 2.0.40 | Abstracción y sesiones MySQL |
| PyMySQL | 1.1.1 | Controlador SQLAlchemy para MySQL |
| python-dotenv | 1.1.0 | Carga de credenciales desde `.env` |
| python-multipart | 0.0.20 | Recepción multipart para `/upload` |
| pytest | 8.3.5 | Pruebas unitarias e integración |
| httpx | 0.28.1 | Cliente de pruebas de API |

Chart.js se entrega en el front-end mediante un archivo local o CDN seleccionable al
implementar, y no corresponde a `requirements.txt`.

## Complexity Tracking

No se identifican violaciones que requieran justificación.
