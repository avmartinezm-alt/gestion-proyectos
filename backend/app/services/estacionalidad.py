from typing import TypedDict

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session


class EstacionalidadError(ValueError):
    pass


class ModalidadEstacionalidad(TypedDict):
    modalidad: str
    indices: list[float]


class EstacionalidadResultado(TypedDict):
    anios_incluidos: list[int]
    anios_excluidos: list[int]
    modalidades: list[ModalidadEstacionalidad]


def obtener_estacionalidad(session: Session) -> EstacionalidadResultado:
    filas_por_anio = (
        session.execute(
            text(
                """
                SELECT tiempo.anio, COUNT(DISTINCT tiempo.mes) AS meses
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
    anios_incluidos = [
        int(fila["anio"]) for fila in filas_por_anio if int(fila["meses"]) == 12
    ]
    anios_excluidos = [
        int(fila["anio"]) for fila in filas_por_anio if int(fila["meses"]) != 12
    ]
    if not anios_incluidos:
        raise EstacionalidadError(
            "No hay años completos (con los 12 meses) para calcular la estacionalidad."
        )

    filas_modalidad_mes = (
        session.execute(
            text(
                """
                SELECT modalidad.modalidad, tiempo.mes,
                       SUM(hecho.cantidad) AS total
                FROM fact_denuncia_mensual AS hecho
                JOIN dim_modalidad AS modalidad
                  ON modalidad.id_modalidad = hecho.id_modalidad
                JOIN dim_tiempo AS tiempo
                  ON tiempo.id_tiempo = hecho.id_tiempo
                WHERE tiempo.anio IN :anios
                GROUP BY modalidad.id_modalidad, modalidad.modalidad, tiempo.mes
                ORDER BY modalidad.modalidad, tiempo.mes
                """
            ).bindparams(bindparam("anios", expanding=True)),
            {"anios": anios_incluidos},
        )
        .mappings()
        .all()
    )
    totales: dict[str, int] = {}
    totales_por_mes: dict[str, list[int]] = {}
    for fila in filas_modalidad_mes:
        modalidad = str(fila["modalidad"])
        mes = int(fila["mes"])
        total = int(fila["total"])
        totales[modalidad] = totales.get(modalidad, 0) + total
        if modalidad not in totales_por_mes:
            totales_por_mes[modalidad] = [0] * 12
        totales_por_mes[modalidad][mes - 1] += total

    if not totales:
        raise EstacionalidadError(
            "No hay datos por modalidad en los años completos para calcular la estacionalidad."
        )

    numero_meses = len(anios_incluidos) * 12
    modalidades: list[ModalidadEstacionalidad] = []
    for modalidad in sorted(totales):
        total_modalidad = totales[modalidad]
        if total_modalidad <= 0:
            raise EstacionalidadError(
                f"No se puede calcular la estacionalidad para «{modalidad}» "
                "porque no tiene denuncias en los años completos."
            )
        promedio_mensual_modalidad = total_modalidad / numero_meses
        indices = [
            round(
                (total_mes / len(anios_incluidos)) / promedio_mensual_modalidad,
                4,
            )
            for total_mes in totales_por_mes[modalidad]
        ]
        modalidades.append({"modalidad": modalidad, "indices": indices})

    return {
        "anios_incluidos": anios_incluidos,
        "anios_excluidos": anios_excluidos,
        "modalidades": modalidades,
    }
