import re
from dataclasses import dataclass
from typing import Mapping

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import ANIO_MINIMO, NOMBRES_MESES, UBIGEO_OBJETIVO, obtener_anio_actual
from app.services.auditoria import registrar_carga


FORMATO_LOTE = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class ResultadoETL:
    filas_insertadas: int
    filas_actualizadas: int
    filas_descartadas_filtro: int


class ETLError(ValueError):
    pass


class LoteStagingNoEncontrado(ETLError):
    pass


def _obtener_id_tiempo(session: Session, anio: int, mes: int) -> int:
    existente = session.execute(
        text(
            "SELECT id_tiempo FROM dim_tiempo "
            "WHERE anio = :anio AND mes = :mes FOR UPDATE"
        ),
        {"anio": anio, "mes": mes},
    ).scalar_one_or_none()
    if existente is not None:
        return int(existente)

    id_tiempo = anio * 100 + mes
    colision = session.execute(
        text("SELECT anio, mes FROM dim_tiempo WHERE id_tiempo = :id FOR UPDATE"),
        {"id": id_tiempo},
    ).first()
    if colision is not None:
        raise ETLError("El identificador de tiempo calculado ya está ocupado.")

    session.execute(
        text(
            """
            INSERT INTO dim_tiempo (id_tiempo, anio, mes, nombre_mes)
            VALUES (:id_tiempo, :anio, :mes, :nombre_mes)
            """
        ),
        {
            "id_tiempo": id_tiempo,
            "anio": anio,
            "mes": mes,
            "nombre_mes": NOMBRES_MESES[mes - 1],
        },
    )
    return id_tiempo


def _obtener_id_ubicacion(
    session: Session,
    ubigeo: str,
    distrito: str,
) -> int:
    existente = session.execute(
        text(
            "SELECT id_ubicacion, distrito FROM dim_ubicacion "
            "WHERE ubigeo = :ubigeo FOR UPDATE"
        ),
        {"ubigeo": ubigeo},
    ).mappings().first()
    if existente is not None:
        id_ubicacion = int(existente["id_ubicacion"])
        if str(existente["distrito"]) != distrito:
            session.execute(
                text(
                    "UPDATE dim_ubicacion SET distrito = :distrito "
                    "WHERE id_ubicacion = :id"
                ),
                {"distrito": distrito, "id": id_ubicacion},
            )
        return id_ubicacion

    resultado = session.execute(
        text(
            "INSERT INTO dim_ubicacion (ubigeo, distrito) "
            "VALUES (:ubigeo, :distrito)"
        ),
        {"ubigeo": ubigeo, "distrito": distrito},
    )
    if resultado.lastrowid is None:
        raise ETLError("No se pudo obtener el identificador de ubicación.")
    return int(resultado.lastrowid)


def _obtener_id_modalidad(session: Session, modalidad: str) -> int:
    existente = session.execute(
        text(
            "SELECT id_modalidad FROM dim_modalidad "
            "WHERE modalidad = :modalidad FOR UPDATE"
        ),
        {"modalidad": modalidad},
    ).scalar_one_or_none()
    if existente is not None:
        return int(existente)

    resultado = session.execute(
        text("INSERT INTO dim_modalidad (modalidad) VALUES (:modalidad)"),
        {"modalidad": modalidad},
    )
    if resultado.lastrowid is None:
        raise ETLError("No se pudo obtener el identificador de modalidad.")
    return int(resultado.lastrowid)


def _normalizar_fila(fila: Mapping[str, object]) -> tuple[int, int, str, str, str, int]:
    try:
        anio = int(fila["anio"])
        mes = int(fila["mes"])
        ubigeo = str(fila["ubigeo"]).strip()
        distrito = str(fila["distrito"]).strip()
        modalidad = str(fila["modalidad"]).strip()
        cantidad = int(fila["cantidad"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ETLError("Una fila de staging contiene datos inválidos.") from exc

    anio_actual = obtener_anio_actual()
    if not ANIO_MINIMO <= anio <= anio_actual:
        raise ETLError(
            "El año de staging debe estar entre "
            f"{ANIO_MINIMO} y {anio_actual}."
        )
    if not 1 <= mes <= 12:
        raise ETLError("El mes de staging debe estar entre 1 y 12.")
    if not ubigeo:
        raise ETLError("El UBIGEO de staging no puede estar vacío.")
    if cantidad < 0:
        raise ETLError("La cantidad de staging no puede ser negativa.")
    return anio, mes, ubigeo, distrito, modalidad, cantidad


def ejecutar_etl(session: Session, lote_id: str) -> ResultadoETL:
    if not FORMATO_LOTE.fullmatch(lote_id):
        raise ETLError("El identificador del lote no es válido.")

    filas_insertadas = 0
    filas_actualizadas = 0
    filas_descartadas_filtro = 0
    filas_recibidas = 0

    try:
        with session.begin():
            filas_staging = (
                session.execute(
                    text(
                        """
                        SELECT fila_csv, anio, mes, ubigeo, distrito, modalidad, cantidad, estado
                        FROM staging_denuncias
                        WHERE lote_id = :lote_id
                        ORDER BY fila_csv
                        FOR UPDATE
                        """
                    ),
                    {"lote_id": lote_id},
                )
                .mappings()
                .all()
            )
            filas_recibidas = len(filas_staging)
            if not filas_staging:
                raise LoteStagingNoEncontrado(
                    "No hay filas de staging para el lote indicado."
                )

            for fila in filas_staging:
                if fila["estado"] not in ("VALIDO", "CARGADO"):
                    raise ETLError(
                        "El lote contiene una fila con estado de staging inválido."
                    )

                anio, mes, ubigeo, distrito, modalidad, cantidad = _normalizar_fila(fila)
                id_tiempo = _obtener_id_tiempo(session, anio, mes)
                if ubigeo != UBIGEO_OBJETIVO:
                    filas_descartadas_filtro += 1
                    continue

                id_ubicacion = _obtener_id_ubicacion(session, ubigeo, distrito)
                id_modalidad = _obtener_id_modalidad(session, modalidad)
                clave = {
                    "id_tiempo": id_tiempo,
                    "id_ubicacion": id_ubicacion,
                    "id_modalidad": id_modalidad,
                }
                existente = session.execute(
                    text(
                        """
                        SELECT cantidad
                        FROM fact_denuncia_mensual
                        WHERE id_tiempo = :id_tiempo
                          AND id_ubicacion = :id_ubicacion
                          AND id_modalidad = :id_modalidad
                        FOR UPDATE
                        """
                    ),
                    clave,
                ).first()
                if existente is None:
                    session.execute(
                        text(
                            """
                            INSERT INTO fact_denuncia_mensual
                                (id_tiempo, id_ubicacion, id_modalidad, cantidad)
                            VALUES
                                (:id_tiempo, :id_ubicacion, :id_modalidad, :cantidad)
                            """
                        ),
                        {**clave, "cantidad": cantidad},
                    )
                    filas_insertadas += 1
                else:
                    session.execute(
                        text(
                            """
                            UPDATE fact_denuncia_mensual
                            SET cantidad = :cantidad
                            WHERE id_tiempo = :id_tiempo
                              AND id_ubicacion = :id_ubicacion
                              AND id_modalidad = :id_modalidad
                            """
                        ),
                        {**clave, "cantidad": cantidad},
                    )
                    filas_actualizadas += 1

            session.execute(
                text(
                    "UPDATE staging_denuncias SET estado = 'CARGADO' "
                    "WHERE lote_id = :lote_id"
                ),
                {"lote_id": lote_id},
            )
    except Exception as exc:
        if isinstance(exc, ETLError):
            mensaje_error = str(exc)
        elif isinstance(exc, SQLAlchemyError):
            mensaje_error = f"Error de base de datos en ETL ({type(exc).__name__})."
        else:
            mensaje_error = f"Error de ETL ({type(exc).__name__})."
        registrar_carga(
            session,
            nombre_archivo=None,
            lote_id=lote_id,
            filas_recibidas=filas_recibidas,
            filas_descartadas_filtro=filas_descartadas_filtro,
            filas_insertadas=0,
            filas_actualizadas=0,
            estado="error",
            mensaje=mensaje_error,
        )
        raise

    resultado = ResultadoETL(
        filas_insertadas=filas_insertadas,
        filas_actualizadas=filas_actualizadas,
        filas_descartadas_filtro=filas_descartadas_filtro,
    )
    registrar_carga(
        session,
        nombre_archivo=None,
        lote_id=lote_id,
        filas_recibidas=filas_recibidas,
        filas_descartadas_filtro=filas_descartadas_filtro,
        filas_insertadas=filas_insertadas,
        filas_actualizadas=filas_actualizadas,
        estado="exito",
        mensaje=None,
    )
    return resultado
