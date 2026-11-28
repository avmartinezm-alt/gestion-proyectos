import re
from dataclasses import dataclass
from datetime import date
from typing import Mapping, Sequence


COLUMNAS_OBLIGATORIAS = ("FECHA", "SECTOR", "TIPO_DELITO", "HORA")
FORMATO_FECHA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
FORMATO_HORA = re.compile(r"[+-]?[0-9]+\Z")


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


def _fecha_valida(valor: str) -> bool:
    if not FORMATO_FECHA.fullmatch(valor):
        return False
    try:
        return date.fromisoformat(valor).isoformat() == valor
    except ValueError:
        return False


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
    faltantes = [columna for columna in COLUMNAS_OBLIGATORIAS if columna not in columnas]
    if faltantes:
        return ResultadoValidacion(
            errores=[
                ErrorValidacion(
                    fila=1,
                    problema=f"Faltan columnas obligatorias: {', '.join(faltantes)}.",
                )
            ]
        )

    errores: list[ErrorValidacion] = []
    for numero_fila, registro in enumerate(filas, start=2):
        fecha = _texto(registro.get("FECHA")).strip()
        if not _fecha_valida(fecha):
            errores.append(
                ErrorValidacion(
                    fila=numero_fila,
                    problema="FECHA debe ser una fecha válida con formato AAAA-MM-DD.",
                )
            )

        hora_texto = _texto(registro.get("HORA")).strip()
        if not FORMATO_HORA.fullmatch(hora_texto):
            errores.append(
                ErrorValidacion(
                    fila=numero_fila,
                    problema="HORA debe ser un número entero entre 0 y 23.",
                )
            )
        elif not 0 <= int(hora_texto) <= 23:
            errores.append(
                ErrorValidacion(
                    fila=numero_fila,
                    problema="HORA debe estar entre 0 y 23.",
                )
            )

        for columna in ("SECTOR", "TIPO_DELITO"):
            if not _texto(registro.get(columna)).strip():
                errores.append(
                    ErrorValidacion(
                        fila=numero_fila,
                        problema=f"{columna} no puede estar vacío.",
                    )
                )

    return ResultadoValidacion(errores=errores)
