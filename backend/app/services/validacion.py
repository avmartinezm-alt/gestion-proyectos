import re
from dataclasses import dataclass
from typing import Mapping, Sequence

from app.config import ANIO_OBJETIVO


COLUMNAS_OBLIGATORIAS = (
    "ANIO_REGISTRO",
    "MES_REGISTRO",
    "DIST_HECHO",
    "UBIGEO_HECHO",
    "P_MODALIDADES",
    "cantidad",
)
FORMATO_ENTERO = re.compile(r"[+-]?[0-9]+\Z")


@dataclass(frozen=True)
class ErrorValidacion:
    fila: int
    problema: str


@dataclass(frozen=True)
class ResultadoValidacion:
    errores: list[ErrorValidacion]

    @property
    def valido(self) -> bool:
        return not self.errores


def _texto(valor: object) -> str:
    return "" if valor is None else str(valor)


def _entero(valor: object) -> int | None:
    texto = _texto(valor).strip()
    if not FORMATO_ENTERO.fullmatch(texto):
        return None
    return int(texto)


def validar_filas(filas: Sequence[Mapping[str, object]]) -> ResultadoValidacion:
    if not filas:
        return ResultadoValidacion(
            errores=[
                ErrorValidacion(
                    fila=1,
                    problema="El archivo CSV no contiene filas de datos.",
                )
            ]
        )

    columnas = set(filas[0])
    errores = [
        ErrorValidacion(
            fila=1,
            problema=f"Falta la columna obligatoria {columna}.",
        )
        for columna in COLUMNAS_OBLIGATORIAS
        if columna not in columnas
    ]
    combinaciones: dict[tuple[int, int, str, str], int] = {}

    for numero_fila, registro in enumerate(filas, start=2):
        anio = _entero(registro.get("ANIO_REGISTRO")) if "ANIO_REGISTRO" in columnas else None
        mes = _entero(registro.get("MES_REGISTRO")) if "MES_REGISTRO" in columnas else None
        cantidad = _entero(registro.get("cantidad")) if "cantidad" in columnas else None
        ubigeo = (
            _texto(registro.get("UBIGEO_HECHO")).strip()
            if "UBIGEO_HECHO" in columnas
            else ""
        )
        modalidad = (
            _texto(registro.get("P_MODALIDADES")).strip()
            if "P_MODALIDADES" in columnas
            else ""
        )

        if "ANIO_REGISTRO" in columnas:
            if anio is None:
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema="ANIO_REGISTRO debe ser un número entero.",
                    )
                )
            elif anio != ANIO_OBJETIVO:
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema=f"ANIO_REGISTRO debe ser {ANIO_OBJETIVO}.",
                    )
                )

        if "MES_REGISTRO" in columnas:
            if mes is None or not 1 <= mes <= 12:
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema="MES_REGISTRO debe ser un entero entre 1 y 12.",
                    )
                )

        if "cantidad" in columnas and (cantidad is None or cantidad < 0):
            errores.append(
                ErrorValidacion(
                    fila=numero_fila,
                    problema="cantidad debe ser un entero mayor o igual a 0.",
                )
            )

        if "UBIGEO_HECHO" in columnas and not ubigeo:
            errores.append(
                ErrorValidacion(
                    fila=numero_fila,
                    problema="UBIGEO_HECHO no puede estar vacío.",
                )
            )

        if (
            "ANIO_REGISTRO" in columnas
            and "MES_REGISTRO" in columnas
            and "UBIGEO_HECHO" in columnas
            and "P_MODALIDADES" in columnas
            and anio is not None
            and mes is not None
            and 1 <= mes <= 12
            and ubigeo
        ):
            combinacion = (anio, mes, ubigeo, modalidad.casefold())
            fila_anterior = combinaciones.get(combinacion)
            if fila_anterior is not None:
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema=(
                            "La combinación de mes, distrito y modalidad está duplicada "
                            f"(también aparece en la fila {fila_anterior})."
                        ),
                    )
                )
            else:
                combinaciones[combinacion] = numero_fila

    return ResultadoValidacion(errores=errores)
