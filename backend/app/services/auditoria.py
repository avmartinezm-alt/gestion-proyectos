import logging
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session


logger = logging.getLogger(__name__)


def registrar_carga(
    session: Session,
    *,
    nombre_archivo: str | None,
    lote_id: str | None,
    filas_recibidas: int,
    filas_descartadas_filtro: int,
    filas_insertadas: int,
    filas_actualizadas: int,
    estado: Literal["exito", "error"],
    mensaje: str | None,
) -> None:
    try:
        session.execute(
            text(
                """
                INSERT INTO carga_log (
                    nombre_archivo,
                    lote_id,
                    filas_recibidas,
                    filas_descartadas_filtro,
                    filas_insertadas,
                    filas_actualizadas,
                    estado,
                    mensaje
                )
                VALUES (
                    :nombre_archivo,
                    :lote_id,
                    :filas_recibidas,
                    :filas_descartadas_filtro,
                    :filas_insertadas,
                    :filas_actualizadas,
                    :estado,
                    :mensaje
                )
                """
            ),
            {
                "nombre_archivo": nombre_archivo,
                "lote_id": lote_id,
                "filas_recibidas": filas_recibidas,
                "filas_descartadas_filtro": filas_descartadas_filtro,
                "filas_insertadas": filas_insertadas,
                "filas_actualizadas": filas_actualizadas,
                "estado": estado,
                "mensaje": mensaje,
            },
        )
        session.commit()
    except Exception:
        logger.exception(
            "No se pudo registrar la auditoría de carga (lote_id=%s, estado=%s).",
            lote_id,
            estado,
        )
        try:
            session.rollback()
        except Exception:
            logger.exception(
                "No se pudo revertir la transacción fallida de auditoría (lote_id=%s).",
                lote_id,
            )
