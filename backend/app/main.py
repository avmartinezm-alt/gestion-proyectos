from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(
    title="Datamart Denuncias SJL",
    description=(
        "Aplicación personal de aprendizaje con estadísticas agregadas ficticias de 2025."
    ),
    version="0.1.0",
)
app.include_router(router)
app.mount(
    "/",
    StaticFiles(directory=str(FRONTEND_DIR), html=True),
    name="frontend",
)
