USE datamart_sjl_2025;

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
