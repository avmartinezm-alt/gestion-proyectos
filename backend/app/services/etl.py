import hashlib
import re
from dataclasses import dataclass
from datetime import date
from typing import Mapping

from sqlalchemy import text
from sqlalchemy.orm import Session


DIAS_SEMANA = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)


@dataclass(frozen=True)
class DenunciaTransformada:
    fecha: date
    anio: int
    mes: int
    dia_semana: str
    sector: str
    categoria: str
    hora: int


@dataclass(frozen=True)
class ResultadoETL:
    filas_insertadas: int
    filas_reutilizadas: int
    dimensiones_tiempo_nuevas: int
    dimensiones_ubicacion_nuevas: int
    dimensiones_tipo_delito_nuevas: int


class ETLError(ValueError):
    pass


class LoteStagingNoEncontrado(ETLError):
    pass


FORMATO_LOTE = re.compile(r"[0-9a-f]{64}\Z")


def transformar_fila(fila: Mapping[str, object]) -> DenunciaTransformada:
    try:
        fecha = date.fromisoformat(str(fila["fecha"]))
    except (KeyError, ValueError) as exc:
        raise ValueError("La fecha de staging no es válida.") from exc

    sector = str(fila["sector"]).strip()
    categoria = str(fila["tipo_delito"]).strip()
    try:
        hora = int(fila["hora"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("La hora de staging no es un número entero.") from exc

    if not sector or len(sector) > 100:
        raise ValueError("El sector debe contener entre 1 y 100 caracteres.")
    if not categoria or len(categoria) > 100:
        raise ValueError("El tipo de delito debe contener entre 1 y 100 caracteres.")
    if not 0 <= hora <= 23:
        raise ValueError("La hora debe estar entre 0 y 23.")

    return DenunciaTransformada(
        fecha=fecha,
        anio=fecha.year,
        mes=fecha.month,
        dia_semana=DIAS_SEMANA[fecha.weekday()],
        sector=sector,
        categoria=categoria,
        hora=hora,
    )


def _id_dimension(prefijo: str, valor: str) -> str:
    return f"{prefijo}{hashlib.sha256(valor.encode('utf-8')).hexdigest()[:17]}"


def _obtener_id_tiempo(session: Session, denuncia: DenunciaTransformada) -> tuple[int, bool]:
    encontrados = (
        session.execute(
            text("SELECT id_tiempo FROM dim_tiempo WHERE fecha = :fecha"),
            {"fecha": denuncia.fecha},
        )
        .mappings()
        .all()
    )
    if len(encontrados) > 1:
        raise ETLError("Hay más de una dimensión de tiempo para la misma fecha.")
    if encontrados:
        return int(encontrados[0]["id_tiempo"]), False

    id_tiempo = int(denuncia.fecha.strftime("%Y%m%d"))
    colision = session.execute(
        text("SELECT fecha FROM dim_tiempo WHERE id_tiempo = :id_tiempo"),
        {"id_tiempo": id_tiempo},
    ).first()
    if colision is not None:
        raise ETLError("El identificador de tiempo calculado ya pertenece a otra fecha.")

    session.execute(
        text(
            """
            INSERT INTO dim_tiempo (id_tiempo, fecha, anio, mes, dia_semana)
            VALUES (:id_tiempo, :fecha, :anio, :mes, :dia_semana)
            """
        ),
        {
            "id_tiempo": id_tiempo,
            "fecha": denuncia.fecha,
            "anio": denuncia.anio,
            "mes": denuncia.mes,
            "dia_semana": denuncia.dia_semana,
        },
    )
    return id_tiempo, True


def _obtener_id_ubicacion(session: Session, sector: str) -> tuple[str, bool]:
    encontrados = (
        session.execute(
            text(
                "SELECT id_ubicacion, sector FROM dim_ubicacion "
                "WHERE TRIM(sector) = :sector"
            ),
            {"sector": sector},
        )
        .mappings()
        .all()
    )
    if len(encontrados) > 1:
        raise ETLError("Hay más de una dimensión de ubicación para el mismo sector.")
    if encontrados:
        return str(encontrados[0]["id_ubicacion"]), False

    id_ubicacion = _id_dimension("UBI", sector)
    colision = session.execute(
        text("SELECT sector FROM dim_ubicacion WHERE id_ubicacion = :id_ubicacion"),
        {"id_ubicacion": id_ubicacion},
    ).first()
    if colision is not None:
        raise ETLError("El identificador de ubicación calculado ya está ocupado.")

    session.execute(
        text("INSERT INTO dim_ubicacion (id_ubicacion, sector) VALUES (:id, :sector)"),
        {"id": id_ubicacion, "sector": sector},
    )
    return id_ubicacion, True


def _obtener_id_tipo_delito(session: Session, categoria: str) -> tuple[str, bool]:
    encontrados = (
        session.execute(
            text(
                "SELECT id_tipo_delito, categoria FROM dim_tipo_delito "
                "WHERE TRIM(categoria) = :categoria"
            ),
            {"categoria": categoria},
        )
        .mappings()
        .all()
    )
    if len(encontrados) > 1:
        raise ETLError("Hay más de una dimensión para el mismo tipo de delito.")
    if encontrados:
        return str(encontrados[0]["id_tipo_delito"]), False

    id_tipo_delito = _id_dimension("TIP", categoria)
    colision = session.execute(
        text(
            "SELECT categoria FROM dim_tipo_delito "
            "WHERE id_tipo_delito = :id_tipo_delito"
        ),
        {"id_tipo_delito": id_tipo_delito},
    ).first()
    if colision is not None:
        raise ETLError("El identificador de tipo de delito calculado ya está ocupado.")

    session.execute(
        text(
            """
            INSERT INTO dim_tipo_delito (id_tipo_delito, categoria)
            VALUES (:id_tipo_delito, :categoria)
            """
        ),
        {"id_tipo_delito": id_tipo_delito, "categoria": categoria},
    )
    return id_tipo_delito, True


def ejecutar_etl(session: Session, lote_id: str) -> ResultadoETL:
    if not FORMATO_LOTE.fullmatch(lote_id):
        raise ETLError("El identificador del lote no es válido.")

    filas_insertadas = 0
    filas_reutilizadas = 0
    tiempos_nuevos = 0
    ubicaciones_nuevas = 0
    tipos_nuevos = 0

    with session.begin():
        filas_staging = (
            session.execute(
                text(
                    """
                    SELECT fila_csv, fecha, sector, tipo_delito, hora, estado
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
        if not filas_staging:
            raise LoteStagingNoEncontrado(
                "No hay filas de staging para el lote indicado."
            )

        for fila in filas_staging:
            if fila["estado"] not in ("VALIDO", "CARGADO"):
                raise ETLError("El lote contiene una fila con estado de staging inválido.")

            fila_csv = int(fila["fila_csv"])
            origen = session.execute(
                text(
                    """
                    SELECT id_denuncia
                    FROM etl_denuncia_origen
                    WHERE lote_id = :lote_id AND fila_csv = :fila_csv
                    """
                ),
                {"lote_id": lote_id, "fila_csv": fila_csv},
            ).first()
            if origen is not None:
                filas_reutilizadas += 1
                continue
            if fila["estado"] == "CARGADO":
                raise ETLError("Una fila figura cargada pero no tiene trazabilidad ETL.")

            try:
                denuncia = transformar_fila(fila)
            except ValueError as exc:
                raise ETLError(str(exc)) from exc
            id_tiempo, tiempo_nuevo = _obtener_id_tiempo(session, denuncia)
            id_ubicacion, ubicacion_nueva = _obtener_id_ubicacion(
                session,
                denuncia.sector,
            )
            id_tipo_delito, tipo_nuevo = _obtener_id_tipo_delito(
                session,
                denuncia.categoria,
            )
            tiempos_nuevos += int(tiempo_nuevo)
            ubicaciones_nuevas += int(ubicacion_nueva)
            tipos_nuevos += int(tipo_nuevo)

            resultado = session.execute(
                text(
                    """
                    INSERT INTO fact_denuncia
                        (id_tiempo, id_ubicacion, id_tipo_delito, hora, cantidad)
                    VALUES
                        (:id_tiempo, :id_ubicacion, :id_tipo_delito, :hora, 1)
                    """
                ),
                {
                    "id_tiempo": id_tiempo,
                    "id_ubicacion": id_ubicacion,
                    "id_tipo_delito": id_tipo_delito,
                    "hora": denuncia.hora,
                },
            )
            id_denuncia = resultado.lastrowid
            if id_denuncia is None:
                raise ETLError("No se pudo obtener el identificador de la denuncia.")

            session.execute(
                text(
                    """
                    INSERT INTO etl_denuncia_origen (lote_id, fila_csv, id_denuncia)
                    VALUES (:lote_id, :fila_csv, :id_denuncia)
                    """
                ),
                {
                    "lote_id": lote_id,
                    "fila_csv": fila_csv,
                    "id_denuncia": id_denuncia,
                },
            )
            filas_insertadas += 1

        session.execute(
            text("UPDATE staging_denuncias SET estado = 'CARGADO' WHERE lote_id = :lote_id"),
            {"lote_id": lote_id},
        )

    return ResultadoETL(
        filas_insertadas=filas_insertadas,
        filas_reutilizadas=filas_reutilizadas,
        dimensiones_tiempo_nuevas=tiempos_nuevos,
        dimensiones_ubicacion_nuevas=ubicaciones_nuevas,
        dimensiones_tipo_delito_nuevas=tipos_nuevos,
    )
