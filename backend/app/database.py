from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import get_database_url


engine: Engine = create_engine(
    get_database_url(),
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def verify_connection() -> tuple[str, int]:
    with engine.connect() as connection:
        row = connection.execute(text("SELECT DATABASE(), 1")).one()
    return row[0], row[1]
