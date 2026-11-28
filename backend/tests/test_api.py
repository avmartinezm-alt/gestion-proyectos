import hashlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api import routes
from app.database import get_db
from app.main import app
from app.services.carga import UPLOADS_DIR
from app.services.kpis import KPIError


@pytest.fixture
def client() -> TestClient:
    app.dependency_overrides[get_db] = lambda: None
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_validate_returns_errors_with_csv_line_number(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_if_staged(*args: object, **kwargs: object) -> int:
        raise AssertionError("Un CSV inválido no debe guardarse en staging.")

    monkeypatch.setattr(routes, "guardar_staging", fail_if_staged)
    contents = (
        b"FECHA,SECTOR,TIPO_DELITO,HORA\n"
        b"2025-02-30,,Delito Ficticio,28\n"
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
    assert any("FECHA" in error["problema"] for error in body["errores"])
    assert not (UPLOADS_DIR / f"{lote_id}.csv").exists()


def test_validate_saves_valid_rows_and_returns_maximum_preview(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filas = [
        f"2025-02-{dia:02d},Sector Ficticio,Delito Ficticio,8"
        for dia in range(1, 13)
    ]
    contents = (
        "FECHA,SECTOR,TIPO_DELITO,HORA\n" + "\n".join(filas) + "\n"
    ).encode("utf-8")
    lote_id = hashlib.sha256(contents).hexdigest()
    llamadas: list[tuple[str, int]] = []

    def guardar(
        session: object,
        submitted_lote_id: str,
        submitted_rows: list[dict[str, str]],
    ) -> int:
        llamadas.append((submitted_lote_id, len(submitted_rows)))
        return len(submitted_rows)

    monkeypatch.setattr(routes, "guardar_staging", guardar)
    try:
        uploaded = client.post(
            "/upload",
            files={"file": ("denuncias.csv", contents, "text/csv")},
        )
        assert uploaded.status_code == 200

        response = client.post("/validate", json={"lote_id": lote_id})

        assert response.status_code == 200
        body = response.json()
        assert body["valido"] is True
        assert body["filas_validas"] == 12
        assert len(body["vista_previa"]) == 10
        assert llamadas == [(lote_id, 12)]
    finally:
        (UPLOADS_DIR / f"{lote_id}.csv").unlink(missing_ok=True)


def test_validate_returns_not_found_for_unknown_batch(client: TestClient) -> None:
    response = client.post("/validate", json={"lote_id": "0" * 64})

    assert response.status_code == 404
    assert response.json()["detail"] == "No se encontró el archivo CSV de este lote."


def test_kpis_returns_explicit_error_when_there_are_no_records(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_data(session: object) -> dict[str, object]:
        raise KPIError("No hay denuncias integradas para calcular los indicadores.")

    monkeypatch.setattr(routes, "obtener_kpis", no_data)

    response = client.get("/kpis")

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "No hay denuncias integradas para calcular los indicadores."
    )


def test_kpis_database_failure_does_not_return_fallback_data(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def database_failure(session: object) -> dict[str, object]:
        raise SQLAlchemyError("falla de prueba")

    monkeypatch.setattr(routes, "obtener_kpis", database_failure)

    response = client.get("/kpis")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "No fue posible consultar los indicadores en la base de datos."
    }
