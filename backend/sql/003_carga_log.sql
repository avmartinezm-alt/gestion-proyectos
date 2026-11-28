USE datamart_sjl_2025;

CREATE TABLE IF NOT EXISTS carga_log (
    id_carga INT NOT NULL AUTO_INCREMENT,
    fecha_carga DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    nombre_archivo VARCHAR(255) NULL,
    lote_id VARCHAR(64) NULL,
    filas_recibidas INT NOT NULL DEFAULT 0,
    filas_descartadas_filtro INT NOT NULL DEFAULT 0,
    filas_insertadas INT NOT NULL DEFAULT 0,
    filas_actualizadas INT NOT NULL DEFAULT 0,
    estado VARCHAR(20) NOT NULL,
    mensaje TEXT NULL,
    PRIMARY KEY (id_carga),
    CONSTRAINT ck_carga_log_estado CHECK (estado IN ('exito', 'error'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
