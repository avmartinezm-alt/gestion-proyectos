CREATE TABLE IF NOT EXISTS etl_denuncia_origen (
    lote_id CHAR(64) NOT NULL,
    fila_csv INT UNSIGNED NOT NULL,
    id_denuncia INT NOT NULL,
    PRIMARY KEY (lote_id, fila_csv),
    UNIQUE KEY uq_etl_origen_denuncia (id_denuncia),
    CONSTRAINT fk_etl_origen_denuncia
        FOREIGN KEY (id_denuncia) REFERENCES fact_denuncia (id_denuncia)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
