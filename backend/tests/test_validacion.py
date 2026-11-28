import pytest

from app.services.validacion import validar_filas


def fila_valida(**cambios: str) -> dict[str, str]:
    fila = {
        "FECHA": "2025-02-03",
        "SECTOR": "Sector Ficticio",
        "TIPO_DELITO": "Delito Ficticio",
        "HORA": "8",
    }
    fila.update(cambios)
    return fila


def test_acepta_fila_valida_y_limites_de_hora() -> None:
    resultado = validar_filas(
        [
            fila_valida(HORA="0"),
            fila_valida(HORA="23"),
        ]
    )

    assert resultado.valido
    assert resultado.errores == []


@pytest.mark.parametrize(
    ("cambios", "fragmento"),
    [
        ({"FECHA": "2025-2-03"}, "FECHA"),
        ({"FECHA": "2025-02-30"}, "FECHA"),
        ({"HORA": "-1"}, "entre 0 y 23"),
        ({"HORA": "24"}, "entre 0 y 23"),
        ({"HORA": "8.0"}, "número entero"),
        ({"SECTOR": "   "}, "SECTOR"),
        ({"TIPO_DELITO": ""}, "TIPO_DELITO"),
    ],
)
def test_rechaza_valores_invalidos(
    cambios: dict[str, str],
    fragmento: str,
) -> None:
    resultado = validar_filas([fila_valida(**cambios)])

    assert not resultado.valido
    assert resultado.errores[0].fila == 2
    assert any(fragmento in error.problema for error in resultado.errores)


def test_informa_columnas_obligatorias_faltantes_en_la_cabecera() -> None:
    resultado = validar_filas(
        [{"FECHA": "2025-02-03", "HORA": "8"}]
    )

    assert not resultado.valido
    assert resultado.errores[0].fila == 1
    assert "SECTOR" in resultado.errores[0].problema
    assert "TIPO_DELITO" in resultado.errores[0].problema


def test_reporta_todos_los_problemas_con_numero_de_fila() -> None:
    resultado = validar_filas(
        [
            fila_valida(),
            fila_valida(FECHA="fecha-mala", HORA="nueve", SECTOR="", TIPO_DELITO=" "),
        ]
    )

    assert not resultado.valido
    assert len(resultado.errores) == 4
    assert {error.fila for error in resultado.errores} == {3}


def test_rechaza_una_lista_sin_filas() -> None:
    resultado = validar_filas([])

    assert not resultado.valido
    assert resultado.errores[0].fila == 1
    assert "no contiene filas" in resultado.errores[0].problema
