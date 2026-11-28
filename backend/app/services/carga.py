import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pandas.errors import EmptyDataError, ParserError

from app.services.validacion import COLUMNAS_OBLIGATORIAS


BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOADS_DIR = BACKEND_DIR / "data" / "uploads"
FORMATO_LOTE = re.compile(r"[0-9a-f]{64}\Z")


class CargaCsvError(ValueError):
    """Error legible al recibir o interpretar un archivo CSV."""


class LoteCsvNoEncontrado(CargaCsvError):
    """El archivo temporal asociado al lote no existe."""


@dataclass(frozen=True)
class CargaCsv:
    lote_id: str
    nombre_archivo: str
    filas: list[dict[str, str]]


def cargar_csv(contenido: bytes, nombre_archivo: str) -> CargaCsv:
    nombre_limpio = nombre_archivo.replace("\\", "/").rsplit("/", 1)[-1]
    if not nombre_limpio or Path(nombre_limpio).suffix.lower() != ".csv":
        raise CargaCsvError("El archivo debe tener extensión .csv.")
    if not contenido:
        raise CargaCsvError("El archivo CSV está vacío.")

    try:
        tabla = pd.read_csv(
            io.BytesIO(contenido),
            dtype=str,
            encoding="utf-8-sig",
            keep_default_na=False,
        )
    except EmptyDataError as exc:
        raise CargaCsvError("El archivo CSV no contiene encabezados ni filas.") from exc
    except UnicodeDecodeError as exc:
        raise CargaCsvError("El archivo CSV debe estar codificado como UTF-8.") from exc
    except ParserError as exc:
        raise CargaCsvError("No se pudo interpretar la estructura del archivo CSV.") from exc

    if tabla.empty:
        raise CargaCsvError("El archivo CSV no contiene filas de datos.")

    lote_id = hashlib.sha256(contenido).hexdigest()
    ruta_archivo = UPLOADS_DIR / f"{lote_id}.csv"
    try:
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        with ruta_archivo.open("xb") as archivo:
            archivo.write(contenido)
    except FileExistsError:
        if ruta_archivo.read_bytes() != contenido:
            raise CargaCsvError("No se pudo identificar el lote de forma segura.")
    except OSError as exc:
        raise CargaCsvError("No se pudo guardar temporalmente el archivo CSV.") from exc

    filas_originales = tabla.to_dict(orient="records")
    filas = [
        {
            columna: fila[columna]
            for columna in COLUMNAS_OBLIGATORIAS
            if columna in fila
        }
        for fila in filas_originales
    ]
    return CargaCsv(
        lote_id=lote_id,
        nombre_archivo=nombre_limpio,
        filas=filas,
    )


def cargar_lote_guardado(lote_id: str) -> CargaCsv:
    if not FORMATO_LOTE.fullmatch(lote_id):
        raise CargaCsvError("El identificador del lote no es válido.")

    ruta_archivo = UPLOADS_DIR / f"{lote_id}.csv"
    try:
        contenido = ruta_archivo.read_bytes()
    except FileNotFoundError as exc:
        raise LoteCsvNoEncontrado("No se encontró el archivo CSV de este lote.") from exc
    except OSError as exc:
        raise CargaCsvError("No se pudo leer el archivo CSV guardado.") from exc

    return cargar_csv(contenido, ruta_archivo.name)


def eliminar_lote(lote_id: str) -> None:
    if not FORMATO_LOTE.fullmatch(lote_id):
        raise CargaCsvError("El identificador del lote no es válido.")

    try:
        (UPLOADS_DIR / f"{lote_id}.csv").unlink(missing_ok=True)
    except OSError as exc:
        raise CargaCsvError("No se pudo eliminar el archivo CSV temporal.") from exc
