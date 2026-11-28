import hashlib
import uuid

import pytest
from sqlalchemy import bindparam, text

from app.config import ANIO_OBJETIVO, UBIGEO_OBJETIVO
from app.database import SessionLocal
from app.services.etl import ETLError, ejecutar_etl
from app.services.staging import guardar_staging


def _nuevo_lote() -> str:
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()


def _fila(mes: int, modalidad: str, cantidad: int, ubigeo: str = UBIGEO_OBJETIVO) -> dict[str, str]:
    return {
        "ANIO_REGISTRO": str(ANIO_OBJETIVO),
        "MES_REGISTRO": str(mes),
        "DIST_HECHO": "SAN JUAN DE LURIGANCHO",
        "UBIGEO_HECHO": ubigeo,
        "P_MODALIDADES": modalidad,
        "cantidad": str(cantidad),
    }


def _preexistencias() -> tuple[set[int], bool]:
    with SessionLocal() as session:
        meses = set(
            session.execute(
                text("SELECT mes FROM dim_tiempo WHERE anio = :anio"),
                {"anio": ANIO_OBJETIVO},
            ).scalars()
        )
        ubicacion = session.execute(
            text("SELECT 1 FROM dim_ubicacion WHERE ubigeo = :ubigeo"),
            {"ubigeo": UBIGEO_OBJETIVO},
        ).first()
    return meses, ubicacion is not None


def _limpiar(
    lotes: list[str],
    modalidades: list[str],
    meses_nuevos: set[int],
    ubicacion_nueva: bool,
) -> None:
    with SessionLocal.begin() as session:
        for lote_id in lotes:
            session.execute(
                text("DELETE FROM staging_denuncias WHERE lote_id = :lote_id"),
                {"lote_id": lote_id},
            )
        ids_modalidad = session.execute(
            text(
                "SELECT id_modalidad FROM dim_modalidad "
                "WHERE modalidad IN :modalidades"
            ).bindparams(bindparam("modalidades", expanding=True)),
            {"modalidades": modalidades},
        ).scalars().all()
        if ids_modalidad:
            session.execute(
                text(
                    "DELETE FROM fact_denuncia_mensual "
                    "WHERE id_modalidad IN :ids"
                ).bindparams(bindparam("ids", expanding=True)),
                {"ids": ids_modalidad},
            )
        session.execute(
            text(
                "DELETE FROM dim_modalidad WHERE modalidad IN :modalidades"
            ).bindparams(bindparam("modalidades", expanding=True)),
            {"modalidades": modalidades},
        )
        for mes in meses_nuevos:
            session.execute(
                text(
                    """
                    DELETE FROM dim_tiempo
                    WHERE anio = :anio AND mes = :mes
                      AND NOT EXISTS (
                          SELECT 1 FROM fact_denuncia_mensual
                          WHERE fact_denuncia_mensual.id_tiempo = dim_tiempo.id_tiempo
                      )
                    """
                ),
                {"anio": ANIO_OBJETIVO, "mes": mes},
            )
        if ubicacion_nueva:
            session.execute(
                text(
                    """
                    DELETE FROM dim_ubicacion
                    WHERE ubigeo = :ubigeo
                      AND NOT EXISTS (
                          SELECT 1 FROM fact_denuncia_mensual
                          WHERE fact_denuncia_mensual.id_ubicacion =
                                dim_ubicacion.id_ubicacion
                      )
                    """
                ),
                {"ubigeo": UBIGEO_OBJETIVO},
            )


def test_etl_upserts_monthly_facts_and_counts_filtered_rows() -> None:
    lote_inicial = _nuevo_lote()
    lote_actualizacion = _nuevo_lote()
    sufijo = uuid.uuid4().hex[:12]
    modalidad_base = f"Prueba base {sufijo}"
    modalidad_extra = f"Prueba extra {sufijo}"
    modalidad_filtrada = f"Prueba filtrada {sufijo}"
    modalidades = [modalidad_base, modalidad_extra, modalidad_filtrada]
    meses_existentes, ubicacion_existia = _preexistencias()
    meses_nuevos = set(range(1, 13)) - meses_existentes

    filas = [_fila(mes, modalidad_base, mes * 10) for mes in range(1, 13)]
    filas.extend(
        [
            _fila(1, modalidad_extra, 5),
            _fila(1, modalidad_filtrada, 500, ubigeo="otra-ubicacion"),
        ]
    )
    try:
        with SessionLocal() as session:
            assert guardar_staging(session, lote_inicial, filas) == 14
        with SessionLocal() as session:
            primera = ejecutar_etl(session, lote_inicial)
        with SessionLocal() as session:
            repetida = ejecutar_etl(session, lote_inicial)

        assert primera.filas_insertadas == 13
        assert primera.filas_actualizadas == 0
        assert primera.filas_descartadas_filtro == 1
        assert repetida.filas_insertadas == 0
        assert repetida.filas_actualizadas == 13
        assert repetida.filas_descartadas_filtro == 1

        with SessionLocal() as session:
            actualizaciones = session.execute(
                text(
                    """
                    SELECT estado
                    FROM staging_denuncias
                    WHERE lote_id = :lote_id
                    """
                ),
                {"lote_id": lote_inicial},
            ).scalars().all()
            cantidad_hechos = session.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM fact_denuncia_mensual AS hecho
                    JOIN dim_modalidad AS modalidad
                      ON modalidad.id_modalidad = hecho.id_modalidad
                    WHERE modalidad.modalidad IN :modalidades
                    """
                ).bindparams(bindparam("modalidades", expanding=True)),
                {"modalidades": [modalidad_base, modalidad_extra]},
            ).scalar_one()
        assert actualizaciones == ["CARGADO"] * 14
        assert cantidad_hechos == 13

        with SessionLocal() as session:
            assert guardar_staging(
                session,
                lote_actualizacion,
                [_fila(1, modalidad_base, 777)],
            ) == 1
        with SessionLocal() as session:
            actualizada = ejecutar_etl(session, lote_actualizacion)
        assert actualizada.filas_insertadas == 0
        assert actualizada.filas_actualizadas == 1
        assert actualizada.filas_descartadas_filtro == 0

        with SessionLocal() as session:
            cantidad = session.execute(
                text(
                    """
                    SELECT hecho.cantidad
                    FROM fact_denuncia_mensual AS hecho
                    JOIN dim_tiempo AS tiempo
                      ON tiempo.id_tiempo = hecho.id_tiempo
                    JOIN dim_modalidad AS modalidad
                      ON modalidad.id_modalidad = hecho.id_modalidad
                    WHERE tiempo.anio = :anio AND tiempo.mes = 1
                      AND modalidad.modalidad = :modalidad
                    """
                ),
                {"anio": ANIO_OBJETIVO, "modalidad": modalidad_base},
            ).scalar_one()
        assert cantidad == 777
    finally:
        _limpiar(
            [lote_inicial, lote_actualizacion],
            modalidades,
            meses_nuevos,
            not ubicacion_existia,
        )


def test_etl_rolls_back_all_changes_for_corrupt_staging_year() -> None:
    lote_id = _nuevo_lote()
    modalidad = f"Rollback {uuid.uuid4().hex[:12]}"
    meses_existentes, ubicacion_existia = _preexistencias()
    meses_nuevos = {1} - meses_existentes
    try:
        with SessionLocal() as session:
            assert guardar_staging(
                session,
                lote_id,
                [_fila(1, modalidad, 10)],
            ) == 1
        with SessionLocal.begin() as session:
            session.execute(
                text(
                    """
                    INSERT INTO staging_denuncias
                        (lote_id, fila_csv, anio, mes, ubigeo, distrito, modalidad, cantidad)
                    VALUES
                        (:lote_id, 2, 2024, 2, :ubigeo, :distrito, :modalidad, 20)
                    """
                ),
                {
                    "lote_id": lote_id,
                    "ubigeo": UBIGEO_OBJETIVO,
                    "distrito": "SAN JUAN DE LURIGANCHO",
                    "modalidad": modalidad,
                },
            )

        with SessionLocal() as session:
            with pytest.raises(ETLError, match="año de staging"):
                ejecutar_etl(session, lote_id)

        with SessionLocal() as session:
            cantidad_hechos = session.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM fact_denuncia_mensual AS hecho
                    JOIN dim_modalidad AS modalidad
                      ON modalidad.id_modalidad = hecho.id_modalidad
                    WHERE modalidad.modalidad = :modalidad
                    """
                ),
                {"modalidad": modalidad},
            ).scalar_one()
            estados = session.execute(
                text(
                    "SELECT DISTINCT estado FROM staging_denuncias "
                    "WHERE lote_id = :lote_id"
                ),
                {"lote_id": lote_id},
            ).scalars().all()
        assert cantidad_hechos == 0
        assert estados == ["VALIDO"]
    finally:
        _limpiar(
            [lote_id],
            [modalidad],
            meses_nuevos,
            not ubicacion_existia,
        )
