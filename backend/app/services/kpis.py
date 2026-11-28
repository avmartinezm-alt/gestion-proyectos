from typing import TypedDict

from sqlalchemy import text
from sqlalchemy.orm import Session


class KPIError(ValueError):
    pass


class KPIResultado(TypedDict):
    total_denuncias: int
    por_sector: list[dict[str, str | int]]
    por_tipo_delito: list[dict[str, str | int]]
    por_mes: list[dict[str, str | int]]
    por_hora: list[dict[str, int]]


def obtener_kpis(session: Session) -> KPIResultado:
    total = int(
        session.execute(text("SELECT COUNT(*) FROM fact_denuncia")).scalar_one()
    )
    if total == 0:
        raise KPIError("No hay denuncias integradas para calcular los indicadores.")

    por_sector = session.execute(
        text(
            """
            SELECT ubicacion.sector AS sector, COUNT(*) AS total
            FROM fact_denuncia AS hecho
            JOIN dim_ubicacion AS ubicacion
              ON ubicacion.id_ubicacion = hecho.id_ubicacion
            GROUP BY ubicacion.id_ubicacion, ubicacion.sector
            ORDER BY ubicacion.sector
            """
        )
    ).mappings().all()
    por_tipo_delito = session.execute(
        text(
            """
            SELECT tipo.categoria AS tipo_delito, COUNT(*) AS total
            FROM fact_denuncia AS hecho
            JOIN dim_tipo_delito AS tipo
              ON tipo.id_tipo_delito = hecho.id_tipo_delito
            GROUP BY tipo.id_tipo_delito, tipo.categoria
            ORDER BY tipo.categoria
            """
        )
    ).mappings().all()
    por_mes = session.execute(
        text(
            """
            SELECT DATE_FORMAT(tiempo.fecha, '%Y-%m') AS mes, COUNT(*) AS total
            FROM fact_denuncia AS hecho
            JOIN dim_tiempo AS tiempo
              ON tiempo.id_tiempo = hecho.id_tiempo
            GROUP BY DATE_FORMAT(tiempo.fecha, '%Y-%m')
            ORDER BY mes
            """
        )
    ).mappings().all()
    por_hora = session.execute(
        text(
            """
            SELECT hecho.hora AS hora, COUNT(*) AS total
            FROM fact_denuncia AS hecho
            GROUP BY hecho.hora
            ORDER BY hecho.hora
            """
        )
    ).mappings().all()

    return {
        "total_denuncias": total,
        "por_sector": [
            {"sector": str(row["sector"]), "total": int(row["total"])}
            for row in por_sector
        ],
        "por_tipo_delito": [
            {"tipo_delito": str(row["tipo_delito"]), "total": int(row["total"])}
            for row in por_tipo_delito
        ],
        "por_mes": [
            {"mes": str(row["mes"]), "total": int(row["total"])}
            for row in por_mes
        ],
        "por_hora": [
            {"hora": int(row["hora"]), "total": int(row["total"])}
            for row in por_hora
        ],
    }
