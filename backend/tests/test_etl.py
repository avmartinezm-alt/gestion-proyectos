import hashlib
import uuid
from datetime import date

import pytest
from sqlalchemy import bindparam, text

from app.database import SessionLocal
from app.services.etl import ETLError, ejecutar_etl
from app.services.staging import guardar_staging


def _nuevo_lote() -> str:
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()


def _limpiar_lote(
    lote_id: str,
    sector: str,
    categoria: str,
    fechas_nuevas: list[date],
) -> None:
    with SessionLocal.begin() as session:
        ids = session.execute(
            text(
                "SELECT id_denuncia FROM etl_denuncia_origen "
                "WHERE lote_id = :lote_id"
            ),
            {"lote_id": lote_id},
        ).scalars().all()
        session.execute(
            text("DELETE FROM etl_denuncia_origen WHERE lote_id = :lote_id"),
            {"lote_id": lote_id},
        )
        if ids:
            session.execute(
                text("DELETE FROM fact_denuncia WHERE id_denuncia IN :ids").bindparams(
                    bindparam("ids", expanding=True)
                ),
                {"ids": ids},
            )
        session.execute(
            text("DELETE FROM staging_denuncias WHERE lote_id = :lote_id"),
            {"lote_id": lote_id},
        )
        session.execute(
            text(
                """
                DELETE FROM dim_ubicacion
                WHERE sector = :sector
                  AND NOT EXISTS (
                      SELECT 1 FROM fact_denuncia
                      WHERE fact_denuncia.id_ubicacion = dim_ubicacion.id_ubicacion
                  )
                """
            ),
            {"sector": sector},
        )
        session.execute(
            text(
                """
                DELETE FROM dim_tipo_delito
                WHERE categoria = :categoria
                  AND NOT EXISTS (
                      SELECT 1 FROM fact_denuncia
                      WHERE fact_denuncia.id_tipo_delito = dim_tipo_delito.id_tipo_delito
                  )
                """
            ),
            {"categoria": categoria},
        )
        for fecha in fechas_nuevas:
            session.execute(
                text(
                    """
                    DELETE FROM dim_tiempo
                    WHERE fecha = :fecha
                      AND NOT EXISTS (
                          SELECT 1 FROM fact_denuncia
                          WHERE fact_denuncia.id_tiempo = dim_tiempo.id_tiempo
                      )
                    """
                ),
                {"fecha": fecha},
            )


def test_etl_is_idempotent_and_marks_batch_as_loaded() -> None:
    lote_id = _nuevo_lote()
    sector = f"TEST-{uuid.uuid4().hex[:12]}"
    categoria = f"TEST-{uuid.uuid4().hex[:12]}"
    fechas = [date(2097, 11, 20), date(2097, 11, 21)]
    with SessionLocal() as session:
        fechas_nuevas = [
            fecha
            for fecha in fechas
            if session.execute(
                text("SELECT 1 FROM dim_tiempo WHERE fecha = :fecha"),
                {"fecha": fecha},
            ).first()
            is None
        ]

    filas = [
        {
            "FECHA": fecha.isoformat(),
            "SECTOR": sector,
            "TIPO_DELITO": categoria,
            "HORA": str(8 + indice),
        }
        for indice, fecha in enumerate(fechas)
    ]
    try:
        with SessionLocal() as session:
            assert guardar_staging(session, lote_id, filas) == 2
        with SessionLocal() as session:
            primera = ejecutar_etl(session, lote_id)
        with SessionLocal() as session:
            segunda = ejecutar_etl(session, lote_id)

        assert primera.filas_insertadas == 2
        assert primera.filas_reutilizadas == 0
        assert segunda.filas_insertadas == 0
        assert segunda.filas_reutilizadas == 2

        with SessionLocal() as session:
            cantidad_hechos = session.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM fact_denuncia AS hecho
                    JOIN etl_denuncia_origen AS origen
                      ON origen.id_denuncia = hecho.id_denuncia
                    WHERE origen.lote_id = :lote_id
                    """
                ),
                {"lote_id": lote_id},
            ).scalar_one()
            cantidad_origenes = session.execute(
                text(
                    "SELECT COUNT(*) FROM etl_denuncia_origen "
                    "WHERE lote_id = :lote_id"
                ),
                {"lote_id": lote_id},
            ).scalar_one()
            estados = session.execute(
                text(
                    "SELECT DISTINCT estado FROM staging_denuncias "
                    "WHERE lote_id = :lote_id"
                ),
                {"lote_id": lote_id},
            ).scalars().all()

        assert cantidad_hechos == cantidad_origenes == 2
        assert estados == ["CARGADO"]
    finally:
        _limpiar_lote(lote_id, sector, categoria, fechas_nuevas)


def test_etl_rolls_back_all_changes_when_a_row_cannot_be_transformed() -> None:
    lote_id = _nuevo_lote()
    sector = f"ROLLBACK-{uuid.uuid4().hex[:10]}"
    categoria = f"ROLLBACK-{uuid.uuid4().hex[:10]}"
    fechas = [date(2097, 11, 22), date(2097, 11, 23)]
    with SessionLocal() as session:
        hechos_antes = session.execute(
            text("SELECT COUNT(*) FROM fact_denuncia")
        ).scalar_one()

    filas = [
        {
            "FECHA": fechas[0].isoformat(),
            "SECTOR": sector,
            "TIPO_DELITO": categoria,
            "HORA": "12",
        },
        {
            "FECHA": fechas[1].isoformat(),
            "SECTOR": "S" * 101,
            "TIPO_DELITO": categoria,
            "HORA": "13",
        },
    ]
    try:
        with SessionLocal() as session:
            guardar_staging(session, lote_id, filas)
        with SessionLocal() as session:
            with pytest.raises(ETLError, match="sector"):
                ejecutar_etl(session, lote_id)

        with SessionLocal() as session:
            hechos_despues = session.execute(
                text("SELECT COUNT(*) FROM fact_denuncia")
            ).scalar_one()
            mapeos = session.execute(
                text(
                    "SELECT COUNT(*) FROM etl_denuncia_origen "
                    "WHERE lote_id = :lote_id"
                ),
                {"lote_id": lote_id},
            ).scalar_one()
            estados = session.execute(
                text(
                    "SELECT DISTINCT estado FROM staging_denuncias "
                    "WHERE lote_id = :lote_id"
                ),
                {"lote_id": lote_id},
            ).scalars().all()

        assert hechos_despues == hechos_antes
        assert mapeos == 0
        assert estados == ["VALIDO"]
    finally:
        _limpiar_lote(lote_id, sector, categoria, fechas)
