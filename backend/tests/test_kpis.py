from typing import Any, cast

import pytest
from sqlalchemy.orm import Session

from app.config import NOMBRES_MESES
from app.services.kpis import KPIError, obtener_kpis


class ResultadoConsulta:
    def __init__(self, *, valor: int = 0, filas: list[dict[str, Any]] | None = None) -> None:
        self.valor = valor
        self.filas = filas or []

    def scalar_one(self) -> int:
        return self.valor

    def mappings(self) -> "ResultadoConsulta":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self.filas


class SesionKPI:
    def __init__(self, meses: list[dict[str, Any]]) -> None:
        self.meses = meses

    def execute(self, consulta: object, parametros: dict[str, int]) -> ResultadoConsulta:
        sql = str(consulta)
        if "COALESCE(SUM" in sql:
            return ResultadoConsulta(valor=sum(int(fila["total"]) for fila in self.meses))
        if "GROUP BY tiempo.mes" in sql:
            return ResultadoConsulta(filas=self.meses)
        return ResultadoConsulta(
            filas=[
                {"modalidad": "Modalidad A", "total": 50},
                {"modalidad": "Modalidad B", "total": 28},
            ]
        )


def filas_mensuales() -> list[dict[str, Any]]:
    return [
        {"mes": mes, "nombre_mes": NOMBRES_MESES[mes - 1], "total": mes}
        for mes in range(1, 13)
    ]


def test_kpis_devuelve_total_tendencia_porcentajes_y_maximos() -> None:
    resultado = obtener_kpis(cast(Session, SesionKPI(filas_mensuales())))

    assert resultado["anio"] == 2025
    assert resultado["total_denuncias"] == 78
    assert len(resultado["por_mes"]) == 12
    assert resultado["por_mes"][0]["nombre_mes"] == "enero"
    assert resultado["por_modalidad"][0] == {
        "modalidad": "Modalidad A",
        "total": 50,
        "porcentaje": 64.1,
    }
    assert resultado["por_modalidad"][1]["porcentaje"] == 35.9
    assert resultado["modalidad_principal"]["modalidad"] == "Modalidad A"
    assert resultado["mes_mas_denuncias"] == {
        "mes": 12,
        "nombre_mes": "diciembre",
        "total": 12,
    }


def test_kpis_rechaza_tendencia_incompleta() -> None:
    with pytest.raises(KPIError, match="Faltan datos mensuales"):
        obtener_kpis(cast(Session, SesionKPI(filas_mensuales()[:-1])))
