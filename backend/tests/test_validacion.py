from datetime import date

import pytest

from app.config import ANIO_MINIMO, UBIGEO_OBJETIVO
from app.services.validacion import COLUMNAS_OBLIGATORIAS, ErrorValidacion, validar_filas


def fila_valida(**cambios: str) -> dict[str, str]:
    fila = {
        "ANIO_REGISTRO": str(date.today().year),
        "MES_REGISTRO": "1",
        "DIST_HECHO": "SAN JUAN DE LURIGANCHO",
        "UBIGEO_HECHO": UBIGEO_OBJETIVO,
        "P_MODALIDADES": "Modalidad ficticia",
        "cantidad": "12",
    }
    fila.update(cambios)
    return fila


def test_acepta_fila_mensual_y_ignora_columnas_opcionales() -> None:
    filas = [
        fila_valida(
            MES_REGISTRO="1",
            cantidad="0",
            DPTO_HECHO_NEW="LIMA",
            PROV_HECHO="LIMA",
        ),
        fila_valida(MES_REGISTRO="12", P_MODALIDADES="Otra modalidad"),
    ]

    resultado = validar_filas(filas)

    assert resultado.valido
    assert resultado.errores == []


@pytest.mark.parametrize(
    ("cambios", "fragmento"),
    [
        ({"ANIO_REGISTRO": "2025.0"}, "ANIO_REGISTRO debe ser un número entero"),
        (
            {"ANIO_REGISTRO": "9" * 5000},
            "ANIO_REGISTRO debe ser un número entero",
        ),
        ({"ANIO_REGISTRO": str(ANIO_MINIMO - 1)}, "ANIO_REGISTRO debe estar entre"),
        (
            {"ANIO_REGISTRO": str(date.today().year + 1)},
            "ANIO_REGISTRO debe estar entre",
        ),
        ({"MES_REGISTRO": "1.0"}, "MES_REGISTRO debe ser un entero"),
        ({"MES_REGISTRO": "0"}, "MES_REGISTRO debe ser un entero"),
        ({"MES_REGISTRO": "13"}, "MES_REGISTRO debe ser un entero"),
        ({"cantidad": "2.5"}, "cantidad debe ser un entero"),
        ({"cantidad": "-1"}, "cantidad debe ser un entero"),
        ({"UBIGEO_HECHO": "  "}, "UBIGEO_HECHO no puede estar vacío"),
    ],
)
def test_rechaza_valores_mensuales_invalidos(
    cambios: dict[str, str],
    fragmento: str,
) -> None:
    resultado = validar_filas([fila_valida(**cambios)])

    assert not resultado.valido
    assert resultado.errores[0].fila == 2
    assert any(fragmento in error.problema for error in resultado.errores)


def test_informa_todas_las_columnas_obligatorias_faltantes() -> None:
    resultado = validar_filas([{"ANIO_REGISTRO": str(date.today().year)}])

    assert not resultado.valido
    assert {error.fila for error in resultado.errores} == {1}
    assert len(resultado.errores) == len(COLUMNAS_OBLIGATORIAS) - 1
    assert all("columna obligatoria" in error.problema for error in resultado.errores)


def test_reporta_todos_los_problemas_de_una_fila() -> None:
    resultado = validar_filas(
        [
            fila_valida(),
            fila_valida(
                ANIO_REGISTRO=str(ANIO_MINIMO - 1),
                MES_REGISTRO="13",
                UBIGEO_HECHO="",
                cantidad="-1",
            ),
        ]
    )

    assert not resultado.valido
    assert len(resultado.errores) == 4
    assert {error.fila for error in resultado.errores} == {3}


def test_rechaza_combinaciones_de_anio_mes_ubigeo_y_modalidad_repetidas() -> None:
    resultado = validar_filas(
        [
            fila_valida(),
            fila_valida(cantidad="99"),
        ]
    )

    assert not resultado.valido
    assert resultado.errores == [
        ErrorValidacion(
            fila=3,
            problema=(
                "La combinación de año, mes, UBIGEO y modalidad está duplicada "
                "(también aparece en la fila 2)."
            ),
        )
    ]


def test_distintos_anios_o_modalidades_no_son_combinaciones_repetidas() -> None:
    resultado = validar_filas(
        [
            fila_valida(ANIO_REGISTRO=str(ANIO_MINIMO)),
            fila_valida(ANIO_REGISTRO=str(date.today().year)),
            fila_valida(
                ANIO_REGISTRO=str(date.today().year),
                P_MODALIDADES="Otra modalidad",
            ),
        ]
    )

    assert resultado.valido


def test_la_clave_repetida_usa_ubigeo_y_no_el_nombre_del_distrito() -> None:
    primera = fila_valida(DIST_HECHO="ACOBAMBA")
    segunda = fila_valida(DIST_HECHO="OTRO NOMBRE")

    resultado = validar_filas(
        [
            primera,
            segunda,
        ]
    )

    assert not resultado.valido
    assert resultado.errores[0].fila == 3


def test_distinto_ubigeo_no_es_duplicado_aunque_comparta_distrito() -> None:
    resultado = validar_filas(
        [
            fila_valida(DIST_HECHO="ACOBAMBA", UBIGEO_HECHO="090101"),
            fila_valida(DIST_HECHO="ACOBAMBA", UBIGEO_HECHO="120101"),
        ]
    )

    assert resultado.valido


def test_valida_conservando_numero_de_fila_original() -> None:
    resultado = validar_filas(
        [fila_valida(ANIO_REGISTRO="1999")],
        numeros_fila=[84],
    )

    assert not resultado.valido
    assert resultado.errores[0].fila == 84


def test_rechaza_una_lista_sin_filas() -> None:
    resultado = validar_filas([])

    assert not resultado.valido
    assert resultado.errores[0].fila == 1
    assert "no contiene filas" in resultado.errores[0].problema
