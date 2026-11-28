import re
from typing import Mapping, Sequence

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.validacion import (
    ErrorValidacion,
    validar_filas,
)


FORMATO_LOTE = re.compile(r"[0-9a-f]{64}\Z")


class StagingValidationError(ValueError):
    def __init__(self, errores: list[ErrorValidacion]) -> None:
        self.errores = errores
        super().__init__("El archivo contiene errores de validación.")


class StagingConflictError(ValueError):
    pass


def guardar_staging(
    session: Session,
    lote_id: str,
    filas: Sequence[Mapping[str, object]],
) -> int:
    if not FORMATO_LOTE.fullmatch(lote_id):
        raise ValueError("El identificador del lote no tiene formato SHA-256.")

    resultado = validar_filas(filas)
    if not resultado.valido:
        raise StagingValidationError(resultado.errores)

    filas_preparadas = [
        {
            "lote_id": lote_id,
            "fila_csv": numero_fila,
            "anio": int(str(fila["ANIO_REGISTRO"]).strip()),
            "mes": int(str(fila["MES_REGISTRO"]).strip()),
            "ubigeo": str(fila["UBIGEO_HECHO"]).strip(),
            "distrito": str(fila["DIST_HECHO"]).strip(),
            "modalidad": str(fila["P_MODALIDADES"]).strip(),
            "cantidad": int(str(fila["cantidad"]).strip()),
        }
        for numero_fila, fila in enumerate(filas, start=1)
    ]

    with session.begin():
        existentes = (
            session.execute(
                text(
                    """
                    SELECT fila_csv, anio, mes, ubigeo, distrito, modalidad, cantidad
                    FROM staging_denuncias
                    WHERE lote_id = :lote_id
                    ORDER BY fila_csv
                    """
                ),
                {"lote_id": lote_id},
            )
            .mappings()
            .all()
        )

        if existentes:
            filas_existentes = [
                {
                    "lote_id": lote_id,
                    "fila_csv": int(registro["fila_csv"]),
                    "anio": int(registro["anio"]),
                    "mes": int(registro["mes"]),
                    "ubigeo": str(registro["ubigeo"]),
                    "distrito": str(registro["distrito"]),
                    "modalidad": str(registro["modalidad"]),
                    "cantidad": int(registro["cantidad"]),
                }
                for registro in existentes
            ]
            if filas_existentes != filas_preparadas:
                raise StagingConflictError(
                    "El lote ya existe en staging con contenido diferente."
                )
            return len(existentes)

        session.execute(
            text(
                """
                INSERT INTO staging_denuncias
                    (lote_id, fila_csv, anio, mes, ubigeo, distrito, modalidad, cantidad)
                VALUES
                    (:lote_id, :fila_csv, :anio, :mes, :ubigeo, :distrito,
                     :modalidad, :cantidad)
                """
            ),
            filas_preparadas,
        )

    return len(filas_preparadas)
