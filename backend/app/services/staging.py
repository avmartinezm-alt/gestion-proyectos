import re
from typing import Mapping, Sequence

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import UBIGEO_OBJETIVO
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


def filtrar_filas_por_ubigeo(
    filas: Sequence[Mapping[str, object]],
    numeros_fila: Sequence[int] | None = None,
    ubigeo_objetivo: str = UBIGEO_OBJETIVO,
) -> tuple[list[Mapping[str, object]], list[int], int]:
    if numeros_fila is not None and len(numeros_fila) != len(filas):
        raise ValueError("Debe proporcionarse un número de fila para cada registro.")

    filas_filtradas: list[Mapping[str, object]] = []
    numeros_filtrados: list[int] = []
    descartadas = 0

    for indice, fila in enumerate(filas):
        numero_fila = (
            numeros_fila[indice]
            if numeros_fila is not None
            else indice + 2
        )
        if "UBIGEO_HECHO" not in fila:
            filas_filtradas.append(fila)
            numeros_filtrados.append(numero_fila)
            continue

        ubigeo = "" if fila["UBIGEO_HECHO"] is None else str(fila["UBIGEO_HECHO"]).strip()
        if ubigeo == ubigeo_objetivo:
            filas_filtradas.append(fila)
            numeros_filtrados.append(numero_fila)
        else:
            descartadas += 1

    return filas_filtradas, numeros_filtrados, descartadas


def guardar_staging(
    session: Session,
    lote_id: str,
    filas: Sequence[Mapping[str, object]],
    numeros_fila: Sequence[int] | None = None,
    columnas: Sequence[str] | None = None,
) -> int:
    if not FORMATO_LOTE.fullmatch(lote_id):
        raise ValueError("El identificador del lote no tiene formato SHA-256.")

    numeros_filtrados = (
        list(numeros_fila)
        if numeros_fila is not None
        else list(range(2, len(filas) + 2))
    )
    resultado = validar_filas(
        filas,
        numeros_fila=numeros_filtrados,
        columnas=columnas,
    )
    if not resultado.valido:
        raise StagingValidationError(resultado.errores)

    filas_preparadas = [
        {
            "lote_id": lote_id,
            "fila_csv": numero_fila - 1,
            "anio": int(str(fila["ANIO_REGISTRO"]).strip()),
            "mes": int(str(fila["MES_REGISTRO"]).strip()),
            "ubigeo": str(fila["UBIGEO_HECHO"]).strip(),
            "distrito": str(fila["DIST_HECHO"]).strip(),
            "modalidad": str(fila["P_MODALIDADES"]).strip(),
            "cantidad": int(str(fila["cantidad"]).strip()),
        }
        for numero_fila, fila in zip(numeros_filtrados, filas)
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
