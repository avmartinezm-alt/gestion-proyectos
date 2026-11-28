from typing import Any, cast

import pytest
from sqlalchemy.orm import Session

from app.config import NOMBRES_MESES
from app.services.kpis import KPIError, obtener_kpis


class ResultadoConsulta:
    def __init__(self, filas: list[dict[str, Any]]) -> None:
        self.filas = filas

    def mappings(self) -> "ResultadoConsulta":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self.filas


class SesionKPI:
    def __init__(self) -> None:
        self.meses = [
            {"anio": 2024, "mes": 1, "nombre_mes": "enero", "total": 10},
            {"anio": 2024, "mes": 2, "nombre_mes": "febrero", "total": 8},
            {"anio": 2025, "mes": 1, "nombre_mes": "enero", "total": 15},
            {"anio": 2025, "mes": 3, "nombre_mes": "marzo", "total": 5},
        ]
        self.modalidades = {
            None: [
                {"modalidad": "Modalidad A", "total": 24},
                {"modalidad": "Modalidad B", "total": 14},
            ],
            2024: [
                {"modalidad": "Modalidad A", "total": 10},
                {"modalidad": "Modalidad B", "total": 8},
            ],
            2025: [
                {"modalidad": "Modalidad A", "total": 14},
                {"modalidad": "Modalidad B", "total": 6},
            ],
        }

    def execute(
        self,
        consulta: object,
        parametros: dict[str, int | None] | None = None,
    ) -> ResultadoConsulta:
        sql = str(consulta)
        if "GROUP BY tiempo.anio, tiempo.mes" in sql:
            return ResultadoConsulta(self.meses)
        if "GROUP BY tiempo.anio" in sql:
            return ResultadoConsulta(
                [
                    {"anio": 2024, "total": 18},
                    {"anio": 2025, "total": 20},
                ]
            )
        anio = None if parametros is None else parametros["anio"]
        return ResultadoConsulta(self.modalidades[anio])


def test_kpis_return_all_year_trend_and_general_totals() -> None:
    resultado = obtener_kpis(cast(Session, SesionKPI()))

    assert resultado["anios_disponibles"] == [2024, 2025]
    assert resultado["rango_anios"] == {"desde": 2024, "hasta": 2025}
    assert resultado["anio_seleccionado"] is None
    assert resultado["total_denuncias"] == 38
    assert resultado["total_general"] == 38
    assert resultado["total_por_anio"] == [
        {"anio": 2024, "total": 18},
        {"anio": 2025, "total": 20},
    ]
    assert [
        (fila["anio"], fila["mes"], fila["nombre_mes"])
        for fila in resultado["por_mes"]
    ] == [
        (2024, 1, NOMBRES_MESES[0]),
        (2024, 2, NOMBRES_MESES[1]),
        (2025, 1, NOMBRES_MESES[0]),
        (2025, 3, NOMBRES_MESES[2]),
    ]
    assert resultado["por_modalidad"][0] == {
        "modalidad": "Modalidad A",
        "total": 24,
        "porcentaje": 63.16,
    }
    assert resultado["modalidad_principal"]["modalidad"] == "Modalidad A"
    assert resultado["mes_mas_denuncias_general"] == {
        "anio": 2025,
        "mes": 1,
        "nombre_mes": "enero",
        "total": 15,
    }
    assert resultado["anio_mas_denuncias"] == {"anio": 2025, "total": 20}


def test_kpis_filter_selected_year_but_keep_general_series() -> None:
    resultado = obtener_kpis(cast(Session, SesionKPI()), 2024)

    assert resultado["anio_seleccionado"] == 2024
    assert resultado["total_denuncias"] == 18
    assert resultado["total_general"] == 38
    assert len(resultado["por_mes"]) == 4
    assert [fila["modalidad"] for fila in resultado["por_modalidad"]] == [
        "Modalidad A",
        "Modalidad B",
    ]
    assert resultado["por_modalidad"][0]["porcentaje"] == 55.56
    assert resultado["modalidad_principal"]["total"] == 10
    assert resultado["modalidad_principal_general"]["total"] == 24
    assert resultado["mes_mas_denuncias"]["anio"] == 2024
    assert resultado["mes_mas_denuncias"]["mes"] == 1
    assert resultado["mes_mas_denuncias_general"]["anio"] == 2025


def test_kpis_reject_unloaded_year() -> None:
    with pytest.raises(KPIError, match="No hay denuncias agregadas para el año 2026"):
        obtener_kpis(cast(Session, SesionKPI()), 2026)
