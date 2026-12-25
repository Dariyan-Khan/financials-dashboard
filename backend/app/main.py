from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query

from . import catalysts, company, config, service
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


@app.get("/api/company/{id_}")
def company_page(id_: str) -> dict:
    if id_ not in BY_ID or BY_ID[id_].source != "tiingo" or not service.has_stocks():
        raise HTTPException(404, "No such company")
    return company.page(id_)


@app.get("/api/company/{id_}/options")
def company_options(id_: str) -> dict:
    if id_ not in BY_ID or BY_ID[id_].source != "tiingo" or not service.has_stocks():
        raise HTTPException(404, "No such company")
    return company.option_volume(id_)


@app.get("/api/calendar")
def calendar(page: Literal["equities", "commodities"] = "equities") -> dict:
    return catalysts.upcoming(page)
