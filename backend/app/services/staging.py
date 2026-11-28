import re
from datetime import date
from typing import Mapping, Sequence

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.validacion import ErrorValidacion, validar_filas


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
            "fecha": date.fromisoformat(str(fila["FECHA"]).strip()),
            "sector": str(fila["SECTOR"]),
            "tipo_delito": str(fila["TIPO_DELITO"]),
            "hora": int(str(fila["HORA"]).strip()),
        }
        for numero_fila, fila in enumerate(filas, start=1)
    ]

    with session.begin():
        existentes = (
            session.execute(
                text(
                    """
                    SELECT fila_csv, fecha, sector, tipo_delito, hora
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
                    "fila_csv": registro["fila_csv"],
                    "fecha": registro["fecha"],
                    "sector": registro["sector"],
                    "tipo_delito": registro["tipo_delito"],
                    "hora": registro["hora"],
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
                    (lote_id, fila_csv, fecha, sector, tipo_delito, hora)
                VALUES
                    (:lote_id, :fila_csv, :fecha, :sector, :tipo_delito, :hora)
                """
            ),
            filas_preparadas,
        )

    return len(filas_preparadas)
