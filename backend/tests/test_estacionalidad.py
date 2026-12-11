from typing import Any, cast

import pytest
from sqlalchemy.orm import Session

from app.services.estacionalidad import EstacionalidadError, obtener_estacionalidad


class ResultadoConsulta:
    def __init__(self, filas: list[dict[str, Any]]) -> None:
        self.filas = filas

    def mappings(self) -> "ResultadoConsulta":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self.filas


class SesionEstacionalidad:
    def __init__(
        self,
        anios: list[dict[str, int]],
        totales: list[dict[str, str | int]],
    ) -> None:
        self.anios = anios
        self.totales = totales

    def execute(
        self,
        consulta: object,
        parametros: dict[str, list[int]] | None = None,
    ) -> ResultadoConsulta:
        if "COUNT(DISTINCT tiempo.mes)" in str(consulta):
            return ResultadoConsulta(self.anios)
        assert parametros == {"anios": [2023, 2025]}
        return ResultadoConsulta(self.totales)


def test_estacionalidad_usa_solo_anios_completos_y_devuelve_doce_indices() -> None:
    session = SesionEstacionalidad(
        [
            {"anio": 2023, "meses": 12},
            {"anio": 2024, "meses": 11},
            {"anio": 2025, "meses": 12},
        ],
        [
            {"modalidad": "A", "mes": 1, "total": 30},
            {"modalidad": "A", "mes": 2, "total": 10},
            {"modalidad": "A", "mes": 3, "total": 10},
            {"modalidad": "B", "mes": 1, "total": 2},
            {"modalidad": "B", "mes": 2, "total": 2},
        ],
    )

    resultado = obtener_estacionalidad(cast(Session, session))

    assert resultado["anios_incluidos"] == [2023, 2025]
    assert resultado["anios_excluidos"] == [2024]
    modalidad_a = next(
        modalidad
        for modalidad in resultado["modalidades"]
        if modalidad["modalidad"] == "A"
    )
    assert modalidad_a["indices"] == [
        7.2,
        2.4,
        2.4,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
    ]


def test_estacionalidad_falla_si_no_hay_anios_completos() -> None:
    session = SesionEstacionalidad([{"anio": 2024, "meses": 11}], [])

    with pytest.raises(EstacionalidadError, match="No hay años completos"):
        obtener_estacionalidad(cast(Session, session))
