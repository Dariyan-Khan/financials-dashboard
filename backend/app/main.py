from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query

from . import catalysts, company, config, demo, rates, service
from .catalog import BY_ID
from .sources import futures
from .sources.http import SourceError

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
    """A page for a stock, a fund, or a rates market."""
    if id_ in BY_ID and rates.has_page(BY_ID[id_]):
        return rates.page(id_)
    if id_ not in BY_ID or BY_ID[id_].source != "tiingo" or not service.has_stocks():
        raise HTTPException(404, "No such page")
    return company.page(id_)


@app.get("/api/company/{id_}/options")
def company_options(id_: str) -> dict:
    if id_ not in BY_ID or BY_ID[id_].source != "tiingo" or not service.has_stocks():
        raise HTTPException(404, "No such company")
    return company.option_volume(id_)


@app.get("/api/calendar")
def calendar(page: Literal["equities", "commodities", "rates"] = "equities") -> dict:
    return catalysts.upcoming(page)


@app.get("/api/company/{id_}/futures")
def commodity_futures(id_: str) -> dict:
    """The latest settlement. Never saved: see sources/futures.py."""
    if id_ not in futures.NAMES:
        raise HTTPException(404, "No futures price for this")
    if config.DEMO:
        return {"has_key": True, "latest": demo.future(id_), "problem": None}
    if not config.API_NINJAS_KEY:
        return {"has_key": False, "latest": None, "problem": None}
    try:
        return {"has_key": True, "latest": futures.fetch(id_), "problem": None}
    except SourceError as error:
        return {"has_key": True, "latest": None, "problem": str(error)}


@app.get("/api/rates")
def rates_overview() -> dict:
    return rates.overview()
