from pydantic import BaseModel
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import UBIGEO_OBJETIVO
from app.database import get_db
from app.services.carga import (
    CargaCsvError,
    LoteCsvNoEncontrado,
    cargar_csv,
    cargar_lote_guardado,
    eliminar_lote,
)
from app.services.etl import ETLError, LoteStagingNoEncontrado, ejecutar_etl
from app.services.estacionalidad import (
    EstacionalidadError,
    EstacionalidadResultado,
    obtener_estacionalidad,
)
from app.services.kpis import KPIError, KPIResultado, obtener_kpis
from app.services.staging import (
    StagingConflictError,
    StagingValidationError,
    filtrar_filas_por_ubigeo,
    guardar_staging,
)
from app.services.validacion import COLUMNAS_OBLIGATORIAS, validar_filas


router = APIRouter()


class ValidarCsvRequest(BaseModel):
    lote_id: str


class ETLRequest(BaseModel):
    lote_id: str


def _pendiente() -> None:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Este endpoint aún no está implementado.",
    )


@router.post("/upload", tags=["Carga"])
async def upload_csv(file: UploadFile = File(...)) -> dict[str, str | int]:
    try:
        contenido = await file.read()
        carga = cargar_csv(contenido, file.filename or "")
    except CargaCsvError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {
        "lote_id": carga.lote_id,
        "nombre_archivo": carga.nombre_archivo,
        "filas_recibidas": len(carga.filas),
    }


@router.post("/validate", tags=["Validación"])
def validate_csv(
    request: ValidarCsvRequest,
    session: Session = Depends(get_db),
) -> dict[str, object]:
    try:
        carga = cargar_lote_guardado(request.lote_id)
    except LoteCsvNoEncontrado as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except CargaCsvError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    columnas = tuple(carga.filas[0]) if carga.filas else ()
    filas_filtradas, numeros_fila, filas_descartadas = filtrar_filas_por_ubigeo(
        carga.filas
    )
    resultado = validar_filas(
        filas_filtradas,
        numeros_fila=numeros_fila,
        columnas=columnas,
    )
    conteos_filtro = {
        "ubigeo_objetivo": UBIGEO_OBJETIVO,
        "filas_descartadas_filtro": filas_descartadas,
        "filas_filtradas": len(filas_filtradas),
    }
    if not resultado.valido:
        try:
            eliminar_lote(carga.lote_id)
        except CargaCsvError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc
        return {
            "valido": False,
            **conteos_filtro,
            "errores": [
                {"fila": error.fila, "problema": error.problema}
                for error in resultado.errores
            ],
        }

    try:
        filas_guardadas = guardar_staging(
            session,
            carga.lote_id,
            filas_filtradas,
            numeros_fila,
            columnas,
        )
    except StagingValidationError as exc:
        try:
            eliminar_lote(carga.lote_id)
        except CargaCsvError as cleanup_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(cleanup_error),
            ) from cleanup_error
        return {
            "valido": False,
            **conteos_filtro,
            "errores": [
                {"fila": error.fila, "problema": error.problema}
                for error in exc.errores
            ],
        }
    except StagingConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No fue posible guardar las filas validadas en staging.",
        ) from exc

    return {
        "valido": True,
        "mensaje": "El archivo se validó y guardó correctamente.",
        **conteos_filtro,
        "filas_validas": filas_guardadas,
        "vista_previa": [
            {columna: fila[columna] for columna in COLUMNAS_OBLIGATORIAS}
            for fila in filas_filtradas[:10]
        ],
    }


@router.post("/etl", tags=["ETL"])
def run_etl(
    request: ETLRequest,
    session: Session = Depends(get_db),
) -> dict[str, int | str]:
    try:
        resultado = ejecutar_etl(session, request.lote_id)
    except LoteStagingNoEncontrado as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ETLError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo completar la integración ETL.",
        ) from exc

    return {
        "mensaje": "La integración ETL terminó correctamente.",
        "filas_insertadas": resultado.filas_insertadas,
        "filas_actualizadas": resultado.filas_actualizadas,
        "filas_descartadas_filtro": resultado.filas_descartadas_filtro,
    }


@router.get("/kpis", tags=["KPIs"])
def get_kpis(
    anio: int | None = None,
    session: Session = Depends(get_db),
) -> KPIResultado:
    try:
        return obtener_kpis(session, anio)
    except KPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No fue posible consultar los indicadores en la base de datos.",
        ) from exc


@router.get("/dashboard", tags=["Dashboard"])
def get_dashboard(
    anio: int | None = None,
    session: Session = Depends(get_db),
) -> KPIResultado:
    try:
        return obtener_kpis(session, anio)
    except KPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No fue posible consultar los datos del dashboard.",
        ) from exc


@router.get("/estacionalidad", tags=["Estacionalidad"])
def get_estacionalidad(
    session: Session = Depends(get_db),
) -> EstacionalidadResultado:
    try:
        return obtener_estacionalidad(session)
    except EstacionalidadError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No fue posible consultar la estacionalidad en la base de datos.",
        ) from exc
