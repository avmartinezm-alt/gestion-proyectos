# Modelo de datos

## `staging_denuncias`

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

`lote_id` es el SHA-256 hexadecimal del contenido original del CSV; así, volver a subir los
mismos bytes identifica el mismo lote. `fila_csv` comienza en 1 para la primera fila de datos.
No se permite persistir staging si una fila falla la validación.

## Tablas analíticas existentes

DDL recibido mediante `SHOW CREATE TABLE`; la implementación debe conservar estos nombres,
tipos y relaciones, sin recrear ni reemplazar las tablas:

```sql
CREATE TABLE dim_tiempo (
    id_tiempo INT NOT NULL,
    fecha DATE NOT NULL,
    anio INT DEFAULT NULL,
    mes INT DEFAULT NULL,
    dia_semana VARCHAR(12) DEFAULT NULL,
    es_feriado TINYINT DEFAULT '0',
    PRIMARY KEY (id_tiempo)
);

CREATE TABLE dim_ubicacion (
    id_ubicacion VARCHAR(20) NOT NULL,
    sector VARCHAR(100) NOT NULL,
    zona VARCHAR(100) DEFAULT NULL,
    poblacion INT DEFAULT NULL,
    PRIMARY KEY (id_ubicacion)
);

CREATE TABLE dim_tipo_delito (
    id_tipo_delito VARCHAR(20) NOT NULL,
    categoria VARCHAR(100) NOT NULL,
    modalidad VARCHAR(100) DEFAULT NULL,
    PRIMARY KEY (id_tipo_delito)
);

CREATE TABLE fact_denuncia (
    id_denuncia INT NOT NULL AUTO_INCREMENT,
    id_tiempo INT NOT NULL,
    id_ubicacion VARCHAR(20) NOT NULL,
    id_tipo_delito VARCHAR(20) NOT NULL,
    hora INT DEFAULT NULL,
    cantidad INT DEFAULT '1',
    PRIMARY KEY (id_denuncia),
    FOREIGN KEY (id_tiempo) REFERENCES dim_tiempo (id_tiempo),
    FOREIGN KEY (id_ubicacion) REFERENCES dim_ubicacion (id_ubicacion),
    FOREIGN KEY (id_tipo_delito) REFERENCES dim_tipo_delito (id_tipo_delito),
    CHECK (hora BETWEEN 0 AND 23)
);
```

Los índices secundarios y nombres de constraints se omiten aquí; las columnas, tipos,
nullabilidad, clave primaria y relaciones corresponden a la salida proporcionada.

## Identidad de ETL e idempotencia

`fact_denuncia` no contiene `lote_id` ni `fila_csv` y no tiene una clave única natural que
permita distinguir dos denuncias legítimas con los mismos atributos. Para reconocer la
re-ejecución de una fila fuente sin modificar la tabla analítica, se añade una tabla auxiliar:

```sql
CREATE TABLE IF NOT EXISTS etl_denuncia_origen (
    lote_id CHAR(64) NOT NULL,
    fila_csv INT UNSIGNED NOT NULL,
    id_denuncia INT NOT NULL,
    PRIMARY KEY (lote_id, fila_csv),
    UNIQUE KEY uq_etl_origen_denuncia (id_denuncia),
    CONSTRAINT fk_etl_origen_denuncia
        FOREIGN KEY (id_denuncia) REFERENCES fact_denuncia (id_denuncia)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

El ETL consulta esta tabla antes de crear un hecho e inserta el mapeo en la misma transacción.
El SHA-256 del archivo como `lote_id` hace que una nueva carga del mismo archivo mantenga la
misma identidad. Una colisión de ID de dimensión o más de una coincidencia por clave natural
debe producir un error explícito y no una inserción duplicada.

## Mapeo dimensional

- `dim_tiempo`: buscar por `fecha`; insertar `anio`, `mes`, `dia_semana` y conservar
  `es_feriado` en su default cuando la fecha no existe. `id_tiempo` no es autoincremental;
  se genera como entero `AAAAMMDD` y se comprueba que no colisione con otra fecha/ID.
- `dim_ubicacion`: buscar por `sector`; `id_ubicacion` es `VARCHAR(20)`, `zona` y
  `poblacion` son opcionales. Un ID nuevo se forma con el prefijo `UBI` y los primeros
  17 caracteres hexadecimales del SHA-256 del sector normalizado.
- `dim_tipo_delito`: buscar por `categoria`; `id_tipo_delito` es `VARCHAR(20)` y
  `modalidad` es opcional. Un ID nuevo se forma con el prefijo `TIP` y los primeros
  17 caracteres hexadecimales del SHA-256 de la categoría normalizada.
- `fact_denuncia`: insertar `id_tiempo`, `id_ubicacion`, `id_tipo_delito`, `hora` y
  `cantidad=1`; `id_denuncia` es autoincremental.

## Reglas de validación

| Campo | Ubicación | Regla |
|---|---|---|
| Cabecera | `validacion.py` | FECHA, SECTOR, TIPO_DELITO y HORA deben existir |
| FECHA | `validacion.py` | Fecha válida con formato exacto AAAA-MM-DD |
| HORA | `validacion.py` | Entero entre 0 y 23 |
| SECTOR | `validacion.py` | Al menos un carácter distinto de espacio |
| TIPO_DELITO | `validacion.py` | Al menos un carácter distinto de espacio |

Cada error visible incluye número de línea física del CSV y descripción en español
(cabecera = fila 1; la primera fila de datos = fila 2). La clave `fila_csv` de staging
usa el ordinal de datos, comenzando en 1, para identificar la primera fila después de la
cabecera.

## Transformaciones ETL

- Convertir FECHA de texto a fecha MySQL.
- Derivar año, mes y día de la semana.
- Recortar espacios exteriores de SECTOR y TIPO_DELITO.
- Buscar o insertar dimensiones y reutilizar IDs existentes.
- Buscar o insertar cada hecho una sola vez usando su identidad lógica.
- Ejecutar las inserciones dentro de una transacción.
