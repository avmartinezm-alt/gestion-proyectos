import hashlib
import re
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import UBIGEO_OBJETIVO
from app.services import etl
from app.services.etl import ETLError, ejecutar_etl


def _text_sin_for_update(consulta: str) -> object:
    return text(re.sub(r"\s+FOR UPDATE\s*$", "", consulta, flags=re.IGNORECASE))


@pytest.fixture
def etl_session(monkeypatch: pytest.MonkeyPatch):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE staging_denuncias (
                    lote_id VARCHAR(64),
                    fila_csv INTEGER,
                    anio INTEGER,
                    mes INTEGER,
                    ubigeo VARCHAR(20),
                    distrito VARCHAR(255),
                    modalidad VARCHAR(255),
                    cantidad INTEGER,
                    estado VARCHAR(20)
                )
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE fact_denuncia_mensual (
                    id_tiempo INTEGER,
                    id_ubicacion INTEGER,
                    id_modalidad INTEGER,
                    cantidad INTEGER,
                    PRIMARY KEY (id_tiempo, id_ubicacion, id_modalidad)
                )
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE carga_log (
                    id_carga INTEGER PRIMARY KEY AUTOINCREMENT,
                    fecha_carga DATETIME DEFAULT CURRENT_TIMESTAMP,
                    nombre_archivo VARCHAR(255),
                    lote_id VARCHAR(64),
                    filas_recibidas INTEGER,
                    filas_descartadas_filtro INTEGER,
                    filas_insertadas INTEGER,
                    filas_actualizadas INTEGER,
                    estado VARCHAR(20),
                    mensaje TEXT
                )
                """
            )
        )

    session = Session(engine)
    monkeypatch.setattr(etl, "text", _text_sin_for_update)
    monkeypatch.setattr(etl, "_obtener_id_tiempo", lambda _s, anio, mes: anio * 100 + mes)
    monkeypatch.setattr(etl, "_obtener_id_ubicacion", lambda *_args: 1)
    monkeypatch.setattr(etl, "_obtener_id_modalidad", lambda *_args: 1)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _insertar_fila_staging(
    session: Session,
    *,
    anio: int = 2024,
) -> str:
    lote_id = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
    session.execute(
        text(
            """
            INSERT INTO staging_denuncias (
                lote_id, fila_csv, anio, mes, ubigeo, distrito, modalidad, cantidad, estado
            )
            VALUES (
                :lote_id, 1, :anio, 1, :ubigeo, 'SAN JUAN DE LURIGANCHO',
                'Modalidad de prueba', 7, 'VALIDO'
            )
            """
        ),
        {"lote_id": lote_id, "anio": anio, "ubigeo": UBIGEO_OBJETIVO},
    )
    session.commit()
    return lote_id


def test_etl_success_registers_audit_row(etl_session: Session) -> None:
    lote_id = _insertar_fila_staging(etl_session)

    resultado = ejecutar_etl(etl_session, lote_id)

    registro = etl_session.execute(
        text(
            """
            SELECT nombre_archivo, lote_id, filas_recibidas, filas_insertadas,
                   filas_actualizadas, estado, mensaje
            FROM carga_log
            WHERE lote_id = :lote_id
            """
        ),
        {"lote_id": lote_id},
    ).mappings().one()
    assert resultado.filas_insertadas == 1
    assert registro["nombre_archivo"] is None
    assert registro["lote_id"] == lote_id
    assert registro["filas_recibidas"] == 1
    assert registro["filas_insertadas"] == 1
    assert registro["filas_actualizadas"] == 0
    assert registro["estado"] == "exito"
    assert registro["mensaje"] is None


def test_etl_records_error_after_rolling_back(etl_session: Session) -> None:
    lote_id = _insertar_fila_staging(etl_session, anio=1999)

    with pytest.raises(ETLError, match="año de staging"):
        ejecutar_etl(etl_session, lote_id)

    registro = etl_session.execute(
        text(
            """
            SELECT filas_recibidas, filas_insertadas, filas_actualizadas, estado, mensaje
            FROM carga_log
            WHERE lote_id = :lote_id
            """
        ),
        {"lote_id": lote_id},
    ).mappings().one()
    assert registro["filas_recibidas"] == 1
    assert registro["filas_insertadas"] == 0
    assert registro["filas_actualizadas"] == 0
    assert registro["estado"] == "error"
    assert "año de staging" in registro["mensaje"]


def test_audit_failure_does_not_interrupt_successful_etl(
    etl_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    lote_id = _insertar_fila_staging(etl_session)
    execute = etl_session.execute

    def execute_with_audit_failure(consulta: object, *args: object, **kwargs: object):
        if "INSERT INTO carga_log" in str(consulta):
            raise RuntimeError("fallo simulado de auditoría")
        return execute(consulta, *args, **kwargs)

    monkeypatch.setattr(etl_session, "execute", execute_with_audit_failure)
    with caplog.at_level("ERROR", logger="app.services.auditoria"):
        resultado = ejecutar_etl(etl_session, lote_id)

    assert resultado.filas_insertadas == 1
    assert etl_session.execute(
        text("SELECT COUNT(*) FROM fact_denuncia_mensual")
    ).scalar_one() == 1
    assert "No se pudo registrar la auditoría de carga" in caplog.text
