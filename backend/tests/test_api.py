import hashlib
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api import routes
from app.config import UBIGEO_OBJETIVO
from app.database import get_db
from app.main import app
from app.services.carga import UPLOADS_DIR
from app.services.etl import ResultadoETL
from app.services.kpis import KPIError
from app.services.validacion import COLUMNAS_OBLIGATORIAS


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_db] = lambda: None
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_validate_returns_errors_with_csv_line_number(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_if_staged(*args: object, **kwargs: object) -> int:
        raise AssertionError(
            "Un CSV inválido no debe guardarse en staging "
            f"(argumentos: {len(args)}, opciones: {len(kwargs)})."
        )

    monkeypatch.setattr(routes, "guardar_staging", fail_if_staged)
    contents = (
        b"ANIO_REGISTRO,MES_REGISTRO,DIST_HECHO,UBIGEO_HECHO,P_MODALIDADES,cantidad\n"
        b"2024,13,SJL,,Robo,-1\n"
    )
    lote_id = hashlib.sha256(contents).hexdigest()

    uploaded = client.post(
        "/upload",
        files={"file": ("denuncias.csv", contents, "text/csv")},
    )
    assert uploaded.status_code == 200

    response = client.post("/validate", json={"lote_id": lote_id})

    assert response.status_code == 200
    body = response.json()
    assert body["valido"] is False
    assert {error["fila"] for error in body["errores"]} == {2}
    assert len(body["errores"]) == 4
    assert not (UPLOADS_DIR / f"{lote_id}.csv").exists()


def test_validate_saves_valid_rows_and_returns_maximum_preview(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filas = [
        f"2025,{mes},SAN JUAN DE LURIGANCHO,{UBIGEO_OBJETIVO},"
        f"Modalidad {mes},{mes},LIMA,LIMA"
        for mes in range(1, 13)
    ]
    contents = (
        "ANIO_REGISTRO,MES_REGISTRO,DIST_HECHO,UBIGEO_HECHO,"
        "P_MODALIDADES,cantidad,DPTO_HECHO_NEW,PROV_HECHO\n"
        + "\n".join(filas)
        + "\n"
    ).encode("utf-8")
    lote_id = hashlib.sha256(contents).hexdigest()
    llamadas: list[tuple[str, int]] = []

    def guardar(
        session: object,
        submitted_lote_id: str,
        submitted_rows: list[dict[str, str]],
    ) -> int:
        assert session is None
        llamadas.append((submitted_lote_id, len(submitted_rows)))
        return len(submitted_rows)

    monkeypatch.setattr(routes, "guardar_staging", guardar)
    try:
        uploaded = client.post(
            "/upload",
            files={"file": ("denuncias_mensuales.csv", contents, "text/csv")},
        )
        assert uploaded.status_code == 200

        response = client.post("/validate", json={"lote_id": lote_id})

        assert response.status_code == 200
        body = response.json()
        assert body["valido"] is True
        assert body["filas_validas"] == 12
        assert len(body["vista_previa"]) == 10
        assert set(body["vista_previa"][0]) == set(COLUMNAS_OBLIGATORIAS)
        assert llamadas == [(lote_id, 12)]
    finally:
        (UPLOADS_DIR / f"{lote_id}.csv").unlink(missing_ok=True)


def test_validate_returns_not_found_for_unknown_batch(client: TestClient) -> None:
    response = client.post("/validate", json={"lote_id": "0" * 64})

    assert response.status_code == 404
    assert response.json()["detail"] == "No se encontró el archivo CSV de este lote."


def test_validate_reports_missing_columns_without_staging(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_if_staged(*args: object, **kwargs: object) -> int:
        raise AssertionError(
            "Un CSV sin columnas no debe guardarse en staging "
            f"(argumentos: {len(args)}, opciones: {len(kwargs)})."
        )

    monkeypatch.setattr(routes, "guardar_staging", fail_if_staged)
    contents = b"OTRA_COLUMNA\nvalor\n"
    lote_id = hashlib.sha256(contents).hexdigest()

    uploaded = client.post(
        "/upload",
        files={"file": ("sin_columnas.csv", contents, "text/csv")},
    )
    assert uploaded.status_code == 200

    response = client.post("/validate", json={"lote_id": lote_id})

    assert response.status_code == 200
    body = response.json()
    assert body["valido"] is False
    assert len(body["errores"]) == len(COLUMNAS_OBLIGATORIAS)
    assert {error["fila"] for error in body["errores"]} == {1}
    assert not (UPLOADS_DIR / f"{lote_id}.csv").exists()


def test_etl_returns_monthly_upsert_counts(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_etl(session: object, lote_id: str) -> ResultadoETL:
        assert session is None
        assert lote_id == "a" * 64
        return ResultadoETL(
            filas_insertadas=4,
            filas_actualizadas=2,
            filas_descartadas_filtro=3,
        )

    monkeypatch.setattr(routes, "ejecutar_etl", fake_etl)

    response = client.post("/etl", json={"lote_id": "a" * 64})

    assert response.status_code == 200
    assert response.json() == {
        "mensaje": "La integración ETL terminó correctamente.",
        "filas_insertadas": 4,
        "filas_actualizadas": 2,
        "filas_descartadas_filtro": 3,
    }


def test_kpis_returns_explicit_error_when_there_are_no_records(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_data(session: object) -> dict[str, object]:
        assert session is None
        raise KPIError("No hay denuncias agregadas de 2025 para calcular los indicadores.")

    monkeypatch.setattr(routes, "obtener_kpis", no_data)

    response = client.get("/kpis")

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "No hay denuncias agregadas de 2025 para calcular los indicadores."
    )


def test_dashboard_database_failure_does_not_return_fallback_data(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def database_failure(session: object) -> dict[str, object]:
        assert session is None
        raise SQLAlchemyError("falla de prueba")

    monkeypatch.setattr(routes, "obtener_kpis", database_failure)

    response = client.get("/dashboard")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "No fue posible consultar los datos del dashboard."
    }
