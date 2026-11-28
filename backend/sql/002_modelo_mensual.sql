USE datamart_sjl_2025;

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
