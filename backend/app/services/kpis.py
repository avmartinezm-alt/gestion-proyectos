from typing import TypedDict

from sqlalchemy import text
from sqlalchemy.orm import Session


class KPIError(ValueError):
    pass


class KPIResultado(TypedDict):
    anios_disponibles: list[int]
    rango_anios: dict[str, int]
    anio_seleccionado: int | None
    total_denuncias: int
    total_general: int
    total_por_anio: list[dict[str, int]]
    por_mes: list[dict[str, str | int]]
    por_modalidad: list[dict[str, str | int | float]]
    por_modalidad_general: list[dict[str, str | int | float]]
    modalidad_principal: dict[str, str | int | float]
    modalidad_principal_general: dict[str, str | int | float]
    mes_mas_denuncias: dict[str, str | int]
    mes_mas_denuncias_general: dict[str, str | int]
    anio_mas_denuncias: dict[str, int]


def _obtener_modalidades(
    session: Session,
    anio: int | None,
    total: int,
) -> list[dict[str, str | int | float]]:
    filas = session.execute(
        text(
            """
            SELECT modalidad.modalidad, SUM(hecho.cantidad) AS total
            FROM fact_denuncia_mensual AS hecho
            JOIN dim_modalidad AS modalidad
              ON modalidad.id_modalidad = hecho.id_modalidad
            JOIN dim_tiempo AS tiempo
              ON tiempo.id_tiempo = hecho.id_tiempo
            WHERE (:anio IS NULL OR tiempo.anio = :anio)
            GROUP BY modalidad.id_modalidad, modalidad.modalidad
            ORDER BY total DESC, modalidad.modalidad
            """
        ),
        {"anio": anio},
    ).mappings().all()
    if not filas:
        raise KPIError("No hay datos por modalidad para calcular los indicadores.")

    return [
        {
            "modalidad": str(fila["modalidad"]),
            "total": int(fila["total"]),
            "porcentaje": round(int(fila["total"]) * 100 / total, 2),
        }
        for fila in filas
    ]


def _mes_maximo(filas: list[dict[str, str | int]]) -> dict[str, str | int]:
    return max(
        filas,
        key=lambda fila: (
            int(fila["total"]),
            -int(fila["anio"]),
            -int(fila["mes"]),
        ),
    )


def obtener_kpis(session: Session, anio: int | None = None) -> KPIResultado:
    filas_anuales = (
        session.execute(
            text(
                """
                SELECT tiempo.anio, SUM(hecho.cantidad) AS total
                FROM fact_denuncia_mensual AS hecho
                JOIN dim_tiempo AS tiempo
                  ON tiempo.id_tiempo = hecho.id_tiempo
                GROUP BY tiempo.anio
                ORDER BY tiempo.anio
                """
            )
        )
        .mappings()
        .all()
    )
    if not filas_anuales:
        raise KPIError("No hay denuncias agregadas para calcular los indicadores.")

    total_por_anio = [
        {"anio": int(fila["anio"]), "total": int(fila["total"])}
        for fila in filas_anuales
    ]
    anios_disponibles = [fila["anio"] for fila in total_por_anio]
    total_general = sum(fila["total"] for fila in total_por_anio)
    if total_general <= 0:
        raise KPIError("No hay denuncias con cantidades positivas para calcular los indicadores.")
    if anio is not None and anio not in anios_disponibles:
        raise KPIError(f"No hay denuncias agregadas para el año {anio}.")

    totales_por_anio = {fila["anio"]: fila["total"] for fila in total_por_anio}
    total_denuncias = (
        total_general if anio is None else totales_por_anio[anio]
    )
    if total_denuncias <= 0:
        raise KPIError(
            f"No hay denuncias con cantidades positivas para el año {anio}."
        )

    filas_mensuales = (
        session.execute(
            text(
                """
                SELECT tiempo.anio, tiempo.mes, tiempo.nombre_mes,
                       SUM(hecho.cantidad) AS total
                FROM fact_denuncia_mensual AS hecho
                JOIN dim_tiempo AS tiempo
                  ON tiempo.id_tiempo = hecho.id_tiempo
                GROUP BY tiempo.anio, tiempo.mes, tiempo.nombre_mes
                ORDER BY tiempo.anio, tiempo.mes
                """
            )
        )
        .mappings()
        .all()
    )
    por_mes = [
        {
            "anio": int(fila["anio"]),
            "mes": int(fila["mes"]),
            "nombre_mes": str(fila["nombre_mes"]),
            "total": int(fila["total"]),
        }
        for fila in filas_mensuales
    ]
    if not por_mes:
        raise KPIError("No hay datos mensuales para calcular la tendencia.")

    por_modalidad_general = _obtener_modalidades(session, None, total_general)
    por_modalidad = (
        por_modalidad_general
        if anio is None
        else _obtener_modalidades(session, anio, total_denuncias)
    )
    meses_seleccionados = [
        fila for fila in por_mes if anio is None or fila["anio"] == anio
    ]

    return {
        "anios_disponibles": anios_disponibles,
        "rango_anios": {
            "desde": min(anios_disponibles),
            "hasta": max(anios_disponibles),
        },
        "anio_seleccionado": anio,
        "total_denuncias": total_denuncias,
        "total_general": total_general,
        "total_por_anio": total_por_anio,
        "por_mes": por_mes,
        "por_modalidad": por_modalidad,
        "por_modalidad_general": por_modalidad_general,
        "modalidad_principal": por_modalidad[0],
        "modalidad_principal_general": por_modalidad_general[0],
        "mes_mas_denuncias": _mes_maximo(meses_seleccionados),
        "mes_mas_denuncias_general": _mes_maximo(por_mes),
        "anio_mas_denuncias": max(
            total_por_anio,
            key=lambda fila: (fila["total"], -fila["anio"]),
        ),
    }
