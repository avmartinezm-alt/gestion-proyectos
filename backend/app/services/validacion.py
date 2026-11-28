import re
from dataclasses import dataclass
from datetime import date
from typing import Mapping, Sequence

from app.config import ANIO_MINIMO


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
    try:
        return int(texto)
    except ValueError:
        return None


def validar_filas(
    filas: Sequence[Mapping[str, object]],
    numeros_fila: Sequence[int] | None = None,
    columnas: Sequence[str] | None = None,
) -> ResultadoValidacion:
    if numeros_fila is not None and len(numeros_fila) != len(filas):
        raise ValueError("Debe proporcionarse un número de fila para cada registro.")

    columnas_archivo = (
        set(columnas)
        if columnas is not None
        else set(filas[0]) if filas else set()
    )
    errores = [
        ErrorValidacion(
            fila=1,
            problema=f"Falta la columna obligatoria {columna}.",
        )
        for columna in COLUMNAS_OBLIGATORIAS
        if columna not in columnas_archivo
    ]
    if not filas:
        errores.insert(
            0,
            ErrorValidacion(
                fila=1,
                problema="El archivo no contiene filas para validar después del filtro UBIGEO.",
            ),
        )
        return ResultadoValidacion(errores=errores)

    combinaciones: dict[tuple[int, int, str, str], int] = {}
    anio_actual = date.today().year

    for indice, registro in enumerate(filas):
        numero_fila = (
            numeros_fila[indice]
            if numeros_fila is not None
            else indice + 2
        )
        anio = (
            _entero(registro.get("ANIO_REGISTRO"))
            if "ANIO_REGISTRO" in columnas_archivo
            else None
        )
        mes = (
            _entero(registro.get("MES_REGISTRO"))
            if "MES_REGISTRO" in columnas_archivo
            else None
        )
        cantidad = (
            _entero(registro.get("cantidad"))
            if "cantidad" in columnas_archivo
            else None
        )
        ubigeo = (
            _texto(registro.get("UBIGEO_HECHO")).strip()
            if "UBIGEO_HECHO" in columnas_archivo
            else ""
        )
        modalidad = (
            _texto(registro.get("P_MODALIDADES")).strip()
            if "P_MODALIDADES" in columnas_archivo
            else ""
        )

        if "ANIO_REGISTRO" in columnas_archivo:
            if anio is None:
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema="ANIO_REGISTRO debe ser un número entero.",
                    )
                )
            elif not ANIO_MINIMO <= anio <= anio_actual:
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema=(
                            "ANIO_REGISTRO debe estar entre "
                            f"{ANIO_MINIMO} y {anio_actual}."
                        ),
                    )
                )

        if "MES_REGISTRO" in columnas_archivo:
            if mes is None or not 1 <= mes <= 12:
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema="MES_REGISTRO debe ser un entero entre 1 y 12.",
                    )
                )

        if "cantidad" in columnas_archivo and (cantidad is None or cantidad < 0):
            errores.append(
                ErrorValidacion(
                    fila=numero_fila,
                    problema="cantidad debe ser un entero mayor o igual a 0.",
                )
            )

        if "UBIGEO_HECHO" in columnas_archivo and not ubigeo:
            errores.append(
                ErrorValidacion(
                    fila=numero_fila,
                    problema="UBIGEO_HECHO no puede estar vacío.",
                )
            )

        if (
            "ANIO_REGISTRO" in columnas_archivo
            and "MES_REGISTRO" in columnas_archivo
            and "UBIGEO_HECHO" in columnas_archivo
            and "P_MODALIDADES" in columnas_archivo
            and anio is not None
            and ANIO_MINIMO <= anio <= anio_actual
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
                            "La combinación de año, mes, UBIGEO y modalidad está duplicada "
                            f"(también aparece en la fila {fila_anterior})."
                        ),
                    )
                )
            else:
                combinaciones[combinacion] = numero_fila

    return ResultadoValidacion(errores=errores)
