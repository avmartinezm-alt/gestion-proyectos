import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL


BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

ANIO_MINIMO = 2000
UBIGEO_OBJETIVO = "150132"
NOMBRES_MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def obtener_anio_actual() -> int:
    return date.today().year


@dataclass(frozen=True)
class Settings:
    db_user: str
    db_password: str
    db_host: str
    db_port: int
    db_name: str


def get_settings() -> Settings:
    db_user = os.getenv("DB_USER", "").strip()
    db_password = os.getenv("DB_PASSWORD", "")
    db_host = os.getenv("DB_HOST", "").strip()
    db_name = os.getenv("DB_NAME", "").strip()
    db_port_value = os.getenv("DB_PORT", "3306").strip()

    missing = [
        name
        for name, value in (
            ("DB_USER", db_user),
            ("DB_HOST", db_host),
            ("DB_NAME", db_name),
        )
        if not value
    ]
    if missing:
        raise ValueError(f"Faltan variables de configuración: {', '.join(missing)}")

    try:
        db_port = int(db_port_value)
    except ValueError as exc:
        raise ValueError("DB_PORT debe ser un número entero.") from exc

    if not 1 <= db_port <= 65535:
        raise ValueError("DB_PORT debe estar entre 1 y 65535.")

    return Settings(
        db_user=db_user,
        db_password=db_password,
        db_host=db_host,
        db_port=db_port,
        db_name=db_name,
    )


def get_database_url() -> URL:
    settings = get_settings()
    return URL.create(
        drivername="mysql+pymysql",
        username=settings.db_user,
        password=settings.db_password,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        query={"charset": "utf8mb4"},
    )
