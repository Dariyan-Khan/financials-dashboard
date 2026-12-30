from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query

from . import config, portfolio, service
from .catalog import BY_ID


@asynccontextmanager
async def lifespan(_: FastAPI):
    stop = portfolio.start_recording()
    yield
    if stop:
        stop.set()


app = FastAPI(title="Markets dashboard API", lifespan=lifespan)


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


@app.get("/api/portfolio")
def portfolio_overview() -> dict:
    return portfolio.overview()


@app.get("/api/portfolio/prices/{ticker}")
def portfolio_prices(ticker: str) -> dict:
    found = portfolio.prices(ticker)
    if found is None:
        raise HTTPException(404, "Not a stock you hold or have traded")
    return found
