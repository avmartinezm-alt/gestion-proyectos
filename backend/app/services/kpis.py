from typing import TypedDict

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import ANIO_OBJETIVO


class KPIError(ValueError):
    pass


class KPIResultado(TypedDict):
    anio: int
    total_denuncias: int
    por_mes: list[dict[str, str | int]]
    por_modalidad: list[dict[str, str | int | float]]
    modalidad_principal: dict[str, str | int | float]
    mes_mas_denuncias: dict[str, str | int]


def obtener_kpis(session: Session) -> KPIResultado:
    total = int(
        session.execute(
            text(
                """
                SELECT COALESCE(SUM(hecho.cantidad), 0)
                FROM fact_denuncia_mensual AS hecho
                JOIN dim_tiempo AS tiempo
                  ON tiempo.id_tiempo = hecho.id_tiempo
                WHERE tiempo.anio = :anio
                """
            ),
            {"anio": ANIO_OBJETIVO},
        ).scalar_one()
    )
    if total <= 0:
        raise KPIError(
            f"No hay denuncias agregadas de {ANIO_OBJETIVO} para calcular los indicadores."
        )

    meses = session.execute(
        text(
            """
            SELECT tiempo.mes, tiempo.nombre_mes, SUM(hecho.cantidad) AS total
            FROM fact_denuncia_mensual AS hecho
            JOIN dim_tiempo AS tiempo
              ON tiempo.id_tiempo = hecho.id_tiempo
            WHERE tiempo.anio = :anio
            GROUP BY tiempo.mes, tiempo.nombre_mes
            ORDER BY tiempo.mes
            """
        ),
        {"anio": ANIO_OBJETIVO},
    ).mappings().all()
    meses_encontrados = {int(fila["mes"]) for fila in meses}
    meses_faltantes = sorted(set(range(1, 13)) - meses_encontrados)
    if meses_faltantes:
        listado = ", ".join(str(mes) for mes in meses_faltantes)
        raise KPIError(
            f"Faltan datos mensuales de {ANIO_OBJETIVO} para los meses: {listado}."
        )

    modalidades = session.execute(
        text(
            """
            SELECT modalidad.modalidad, SUM(hecho.cantidad) AS total
            FROM fact_denuncia_mensual AS hecho
            JOIN dim_modalidad AS modalidad
              ON modalidad.id_modalidad = hecho.id_modalidad
            JOIN dim_tiempo AS tiempo
              ON tiempo.id_tiempo = hecho.id_tiempo
            WHERE tiempo.anio = :anio
            GROUP BY modalidad.id_modalidad, modalidad.modalidad
            ORDER BY total DESC, modalidad.modalidad
            """
        ),
        {"anio": ANIO_OBJETIVO},
    ).mappings().all()
    if not modalidades:
        raise KPIError("No hay datos por modalidad para calcular los indicadores.")

    por_mes = [
        {
            "mes": int(fila["mes"]),
            "nombre_mes": str(fila["nombre_mes"]),
            "total": int(fila["total"]),
        }
        for fila in meses
    ]
    por_modalidad = [
        {
            "modalidad": str(fila["modalidad"]),
            "total": int(fila["total"]),
            "porcentaje": round(int(fila["total"]) * 100 / total, 2),
        }
        for fila in modalidades
    ]
    return {
        "anio": ANIO_OBJETIVO,
        "total_denuncias": total,
        "por_mes": por_mes,
        "por_modalidad": por_modalidad,
        "modalidad_principal": por_modalidad[0],
        "mes_mas_denuncias": max(
            por_mes,
            key=lambda fila: (int(fila["total"]), -int(fila["mes"])),
        ),
    }
