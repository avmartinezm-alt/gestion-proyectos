import hashlib
import uuid
from datetime import date

import pytest
from sqlalchemy import bindparam, text

from app.config import UBIGEO_OBJETIVO
from app.database import SessionLocal
from app.services.etl import ETLError, _obtener_id_tiempo, ejecutar_etl
from app.services.staging import guardar_staging


ANIO_ACTUAL = date.today().year


def _nuevo_lote() -> str:
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()


class ResultadoVacio:
    def scalar_one_or_none(self) -> None:
        return None

    def first(self) -> None:
        return None


class SesionTiempo:
    def __init__(self) -> None:
        self.inserciones: list[dict[str, int | str]] = []

    def execute(
        self,
        consulta: object,
        parametros: dict[str, int | str],
    ) -> ResultadoVacio:
        if "INSERT INTO dim_tiempo" in str(consulta):
            self.inserciones.append(parametros)
        return ResultadoVacio()


def _fila(
    mes: int,
    modalidad: str,
    cantidad: int,
    ubigeo: str = UBIGEO_OBJETIVO,
    anio: int = ANIO_ACTUAL,
) -> dict[str, str]:
    return {
        "ANIO_REGISTRO": str(anio),
        "MES_REGISTRO": str(mes),
        "DIST_HECHO": "SAN JUAN DE LURIGANCHO",
        "UBIGEO_HECHO": ubigeo,
        "P_MODALIDADES": modalidad,
        "cantidad": str(cantidad),
    }


def test_etl_time_ids_include_year_and_month() -> None:
    session = SesionTiempo()

    assert _obtener_id_tiempo(session, 2024, 1) == 202401
    assert _obtener_id_tiempo(session, 2025, 1) == 202501
    assert [row["id_tiempo"] for row in session.inserciones] == [202401, 202501]


def _preexistencias(anios: set[int]) -> tuple[set[tuple[int, int]], bool]:
    with SessionLocal() as session:
        meses = set(
            session.execute(
                text(
                    "SELECT anio, mes FROM dim_tiempo "
                    "WHERE anio IN :anios"
                ).bindparams(bindparam("anios", expanding=True)),
                {"anios": sorted(anios)},
            ).tuples()
        )
        ubicacion = session.execute(
            text("SELECT 1 FROM dim_ubicacion WHERE ubigeo = :ubigeo"),
            {"ubigeo": UBIGEO_OBJETIVO},
        ).first()
    return meses, ubicacion is not None


def _limpiar(
    lotes: list[str],
    modalidades: list[str],
    meses_nuevos: set[tuple[int, int]],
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
        for anio, mes in meses_nuevos:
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
                {"anio": anio, "mes": mes},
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


def test_etl_upserts_facts_without_confusing_year_months() -> None:
    lote_inicial = _nuevo_lote()
    lote_actualizacion = _nuevo_lote()
    sufijo = uuid.uuid4().hex[:12]
    modalidad_base = f"Prueba base {sufijo}"
    modalidad_extra = f"Prueba extra {sufijo}"
    modalidad_filtrada = f"Prueba filtrada {sufijo}"
    modalidades = [modalidad_base, modalidad_extra, modalidad_filtrada]
    anio_anterior = ANIO_ACTUAL - 1
    anios = {anio_anterior, ANIO_ACTUAL}
    meses_existentes, ubicacion_existia = _preexistencias(anios)
    meses_candidatos = {
        (anio, mes)
        for anio in anios
        for mes in range(1, 13)
    }
    meses_nuevos = meses_candidatos - meses_existentes

    filas = [_fila(mes, modalidad_base, mes * 10) for mes in range(1, 13)]
    filas.extend(
        [
            _fila(1, modalidad_extra, 5),
            _fila(
                2,
                modalidad_filtrada,
                500,
                ubigeo="otra-ubicacion",
                anio=anio_anterior,
            ),
            _fila(1, modalidad_base, 888, anio=anio_anterior),
        ]
    )
    try:
        with SessionLocal() as session:
            assert guardar_staging(session, lote_inicial, filas) == 15
        with SessionLocal() as session:
            primera = ejecutar_etl(session, lote_inicial)
        with SessionLocal() as session:
            repetida = ejecutar_etl(session, lote_inicial)

        assert primera.filas_insertadas == 14
        assert primera.filas_actualizadas == 0
        assert primera.filas_descartadas_filtro == 1
        assert repetida.filas_insertadas == 0
        assert repetida.filas_actualizadas == 14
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
        assert actualizaciones == ["CARGADO"] * 15
        assert cantidad_hechos == 14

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
            cantidades = session.execute(
                text(
                    """
                    SELECT tiempo.anio, hecho.cantidad
                    FROM fact_denuncia_mensual AS hecho
                    JOIN dim_tiempo AS tiempo
                      ON tiempo.id_tiempo = hecho.id_tiempo
                    JOIN dim_modalidad AS modalidad
                      ON modalidad.id_modalidad = hecho.id_modalidad
                    WHERE tiempo.mes = 1 AND modalidad.modalidad = :modalidad
                      AND tiempo.anio IN :anios
                    """
                ).bindparams(bindparam("anios", expanding=True)),
                {
                    "anios": sorted(anios),
                    "modalidad": modalidad_base,
                },
            ).all()
            tiempo_filtrado = session.execute(
                text(
                    "SELECT COUNT(*) FROM dim_tiempo "
                    "WHERE anio = :anio AND mes = 2"
                ),
                {"anio": anio_anterior},
            ).scalar_one()
        assert {(int(anio), int(cantidad)) for anio, cantidad in cantidades} == {
            (ANIO_ACTUAL, 777),
            (anio_anterior, 888),
        }
        assert tiempo_filtrado == 1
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
    meses_existentes, ubicacion_existia = _preexistencias({ANIO_ACTUAL})
    meses_nuevos = {(ANIO_ACTUAL, 1)} - meses_existentes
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
                        (:lote_id, 2, 1999, 2, :ubigeo, :distrito, :modalidad, 20)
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
