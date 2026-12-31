import json
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import (
    catalysts,
    chat,
    company,
    config,
    crypto,
    demo,
    macro,
    portfolio,
    rates,
    sectors,
    service,
)
from .catalog import BY_ID
from .sources import futures, trading212
from .sources.http import SourceError

CalendarPage = Literal["equities", "commodities", "rates", "crypto", "digest"]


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


@app.get("/api/sectors")
def sector_changes() -> dict:
    return {"flags": sectors.changed()}


@app.get("/api/sectors/{id_}")
def sector_tab(id_: str) -> dict:
    if id_ not in sectors.TABS:
        raise HTTPException(404, "No such sector")
    return sectors.tab(id_)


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
    if id_ in BY_ID and crypto.has_page(BY_ID[id_]):
        return crypto.page(id_)
    if id_ not in BY_ID or BY_ID[id_].source != "tiingo" or not service.has_stocks():
        raise HTTPException(404, "No such page")
    return company.page(id_)


@app.get("/api/company/{id_}/options")
def company_options(id_: str) -> dict:
    if id_ not in BY_ID or BY_ID[id_].source != "tiingo" or not service.has_stocks():
        raise HTTPException(404, "No such company")
    return company.option_volume(id_)


@app.get("/api/calendar")
def calendar(page: CalendarPage = "equities") -> dict:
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


@app.get("/api/macro")
def macro_overview() -> dict:
    return macro.overview()


@app.get("/api/portfolio")
def portfolio_overview() -> dict:
    return portfolio.overview()


def from_dashboard(x_dashboard: Annotated[str | None, Header()] = None) -> None:
    """Refuse orders started by another website.

    A browser adds the saved password to requests from any site, but another site cannot
    add this header without permission, which is never given.
    """
    if x_dashboard != "1":
        raise HTTPException(403, "Orders can only be placed from the dashboard")


class Order(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)
    ticker: str = Field(pattern=r"^[A-Za-z0-9._-]{1,40}$")
    side: Literal["BUY", "SELL"]
    quantity: float = Field(gt=0, le=1e9, allow_inf_nan=False)
    limit: float | None = Field(default=None, gt=0, le=1e9, allow_inf_nan=False)
    keep: bool = False  # keep a limit order open after today


@app.get("/api/portfolio/instruments")
def portfolio_search(q: Annotated[str, Query(min_length=1, max_length=60)]) -> dict:
    return portfolio.search(q)


@app.get("/api/portfolio/orders")
def portfolio_orders() -> dict:
    return portfolio.orders()


@app.post("/api/portfolio/orders", dependencies=[Depends(from_dashboard)])
def place_order(order: Order) -> dict:
    try:
        return portfolio.place(**order.model_dump())
    except trading212.OrderError as error:
        raise HTTPException(400, str(error)) from error


@app.delete("/api/portfolio/orders/{order_id}", dependencies=[Depends(from_dashboard)])
def cancel_order(order_id: int) -> dict:
    try:
        portfolio.cancel(order_id)
    except trading212.OrderError as error:
        raise HTTPException(400, str(error)) from error
    return {"ok": True}


@app.get("/api/portfolio/prices/{ticker}")
def portfolio_prices(ticker: str) -> dict:
    found = portfolio.prices(ticker)
    if found is None:
        raise HTTPException(404, "Not a stock you hold or have traded")
    return found


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class Question(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=60)
    page: str = Field(default="digest", max_length=40)


@app.get("/api/chat")
def chat_ready() -> dict:
    return {"ready": config.DEMO or bool(config.ANTHROPIC_API_KEY)}


@app.post("/api/chat")
def ask(question: Question) -> StreamingResponse:
    """One JSON object per line, as the answer is written."""
    messages = [m.model_dump() for m in question.messages]
    if messages[-1]["role"] != "user":
        raise HTTPException(422, "The last message must be a question")
    return StreamingResponse(
        (json.dumps(part) + "\n" for part in chat.answer(messages, question.page)),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store, no-transform"})  # so nothing holds the text back
