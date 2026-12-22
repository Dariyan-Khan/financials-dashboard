from typing import Annotated

from fastapi import FastAPI, HTTPException, Query

from . import config, service
from .catalog import BY_ID

app = FastAPI(title="Markets dashboard API")


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "demo": config.DEMO}


@app.get("/api/dashboard")
def dashboard() -> dict:
    return service.dashboard()


@app.get("/api/news")
def news() -> dict:
    return service.news()


@app.get("/api/series/{id_}")
def series(id_: str, days: Annotated[int, Query(ge=7, le=config.HISTORY_DAYS)] = 180) -> dict:
    if id_ not in BY_ID:
        raise HTTPException(404, "No such indicator")
    return service.history(id_, days)
