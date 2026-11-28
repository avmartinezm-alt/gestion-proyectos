# Modelo de datos mensual

La base nueva es `datamart_sjl_2025`. El esquema anterior de `datamart2` se conserva
intacto y no participa en el flujo nuevo.

## Staging

`lote_id` es el SHA-256 de los bytes originales del CSV. `fila_csv` identifica el ordinal
original de la fila de datos, empezando en 1; puede tener saltos porque se filtran filas
antes de guardar. Los opcionales `DPTO_HECHO_NEW` y `PROV_HECHO` no se persisten.

```sql
CREATE TABLE IF NOT EXISTS staging_denuncias (
    staging_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    lote_id CHAR(64) NOT NULL,
    fila_csv INT UNSIGNED NOT NULL,
    anio SMALLINT UNSIGNED NOT NULL,
    mes TINYINT UNSIGNED NOT NULL,
    ubigeo VARCHAR(20) NOT NULL,
    distrito VARCHAR(255) NOT NULL,
    modalidad VARCHAR(255) NOT NULL,
    cantidad BIGINT UNSIGNED NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'VALIDO',
    fecha_carga DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (staging_id),
    UNIQUE KEY uq_staging_lote_fila (lote_id, fila_csv),
    CONSTRAINT ck_staging_mes CHECK (mes BETWEEN 1 AND 12),
    CONSTRAINT ck_staging_estado CHECK (estado IN ('VALIDO', 'CARGADO'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

## Dimensiones y hecho

```sql
CREATE TABLE IF NOT EXISTS dim_tiempo (
    id_tiempo INT NOT NULL,
    anio SMALLINT UNSIGNED NOT NULL,
    mes TINYINT UNSIGNED NOT NULL,
    nombre_mes VARCHAR(20) NOT NULL,
    PRIMARY KEY (id_tiempo),
    UNIQUE KEY uq_dim_tiempo_anio_mes (anio, mes),
    CONSTRAINT ck_dim_tiempo_mes CHECK (mes BETWEEN 1 AND 12)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS dim_ubicacion (
    id_ubicacion INT UNSIGNED NOT NULL AUTO_INCREMENT,
    ubigeo VARCHAR(20) NOT NULL,
    distrito VARCHAR(255) NOT NULL,
    PRIMARY KEY (id_ubicacion),
    UNIQUE KEY uq_dim_ubicacion_ubigeo (ubigeo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS dim_modalidad (
    id_modalidad INT UNSIGNED NOT NULL AUTO_INCREMENT,
    modalidad VARCHAR(255) NOT NULL,
    PRIMARY KEY (id_modalidad),
    UNIQUE KEY uq_dim_modalidad_nombre (modalidad)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS fact_denuncia_mensual (
    id_tiempo INT NOT NULL,
    id_ubicacion INT UNSIGNED NOT NULL,
    id_modalidad INT UNSIGNED NOT NULL,
    cantidad BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (id_tiempo, id_ubicacion, id_modalidad),
    CONSTRAINT fk_fact_mensual_tiempo
        FOREIGN KEY (id_tiempo) REFERENCES dim_tiempo (id_tiempo),
    CONSTRAINT fk_fact_mensual_ubicacion
        FOREIGN KEY (id_ubicacion) REFERENCES dim_ubicacion (id_ubicacion),
    CONSTRAINT fk_fact_mensual_modalidad
        FOREIGN KEY (id_modalidad) REFERENCES dim_modalidad (id_modalidad)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

## Identidad y transformaciones

- `id_tiempo = anio * 100 + mes`; la clave natural es `(anio, mes)`.
- Se integra una fila de `dim_tiempo` por cada combinación año-mes presente en staging;
  repetir una clave reutiliza la fila existente.
- `dim_ubicacion` se reutiliza por `ubigeo`; `distrito` se conserva como descripción.
- `dim_modalidad` se reutiliza por el texto normalizado de `P_MODALIDADES`.
- La clave primaria de `fact_denuncia_mensual` es
  `(id_tiempo, id_ubicacion, id_modalidad)`.
- Si esa clave existe, ETL actualiza `cantidad`; si no, inserta un hecho.
- Las cargas de años nuevos agregan sus dimensiones temporales y hechos sin borrar los
  años ya cargados. `dim_ubicacion` se reutiliza o actualiza por UBIGEO.
- Todo el lote se integra y se marca `CARGADO` dentro de una transacción.
- `UBIGEO_OBJETIVO` se configura en `backend/app/config.py`. El lote se filtra en la etapa
  de Staging antes de validar; solo filas del UBIGEO seleccionado se persisten. Se informa
  el número filtrado y el retenido, y las filas descartadas no crean dimensiones ni hechos.
