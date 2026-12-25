"""Readers for FRED, the Bank of England, the ECB and the Bundesbank.

Each returns {series_key: [(iso_date, value), ...]} in date order. Parsing is
kept apart from fetching so that it can be tested without a network.
"""

import csv
import io
import math
import re
from datetime import date, datetime, timedelta
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree

from ..config import HISTORY_DAYS
from .http import SourceError, get

Points = list[tuple[str, float]]


def _start() -> date:
    return date.today() - timedelta(days=HISTORY_DAYS)


def _number(text: str | None) -> float | None:
    """A finite number, or None for the blanks publishers use on holidays."""
    try:
        value = float((text or "").strip())
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _rows(raw: bytes, needed: list[str], label: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig", "replace").strip()))
    if not set(needed) <= set(reader.fieldnames or []):
        raise SourceError(f"{label} sent something other than the expected table")
    return list(reader)


# --- FRED ---------------------------------------------------------------

def parse_fred(raw: bytes, series: str) -> Points:
    rows = _rows(raw, ["observation_date", series], f"FRED ({series})")
    points = [(r["observation_date"], v) for r in rows
              if (v := _number(r[series])) is not None]
    if series.startswith("NASDAQNQ"):
        # Nasdaq's own indices repeat the last value on market holidays, which
        # would read as a day with no change.
        points = [p for n, p in enumerate(points) if n == 0 or p[1] != points[n - 1][1]]
    return points


def fetch_fred(series: str) -> dict[str, Points]:
    # One series per request: FRED answers with a zip file when series of
    # different frequencies are combined.
    raw = get("https://fred.stlouisfed.org/graph/fredgraph.csv",
              {"id": series, "cosd": _start().isoformat()}, f"FRED ({series})")
    return {series: parse_fred(raw, series)}


# --- Bank of England ----------------------------------------------------

BOE_SERIES = ["IUDMNPY", "IUDSOIA", "IUDBEDR"]


def parse_boe(raw: bytes) -> dict[str, Points]:
    out: dict[str, Points] = {s: [] for s in BOE_SERIES}
    for row in _rows(raw, ["DATE", *BOE_SERIES], "The Bank of England"):
        day = datetime.strptime(row["DATE"].strip(), "%d %b %Y").date().isoformat()
        for series in BOE_SERIES:
            if (value := _number(row[series])) is not None:
                out[series].append((day, value))
    return out


def fetch_boe() -> dict[str, Points]:
    raw = get(
        "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp",
        {"csv.x": "yes", "Datefrom": _start().strftime("%d/%b/%Y"), "Dateto": "now",
         "SeriesCodes": ",".join(BOE_SERIES), "CSVF": "TN", "UsingCodes": "Y",
         "VPD": "Y", "VFD": "N"},
        "The Bank of England")
    return parse_boe(raw)


# --- ECB ----------------------------------------------------------------

def parse_ecb_fx(raw: bytes) -> dict[str, Points]:
    """Turn units-per-euro reference rates into the pairs markets quote."""
    out: dict[str, Points] = {"USD": [], "USD / GBP": [], "JPY / USD": []}
    try:
        root = ElementTree.fromstring(raw)
    except ParseError as error:
        raise SourceError("The ECB sent an unreadable exchange rate file") from error
    for day in root.iter():
        when = day.get("time")
        if not when:
            continue
        rates = {c.get("currency"): _number(c.get("rate")) for c in day}
        usd, gbp, jpy = rates.get("USD"), rates.get("GBP"), rates.get("JPY")
        if usd:
            out["USD"].append((when, usd))
            if gbp:
                out["USD / GBP"].append((when, usd / gbp))
            if jpy:
                out["JPY / USD"].append((when, jpy / usd))
    if not out["USD"]:
        raise SourceError("The ECB exchange rate file had no rates in it")
    start = _start().isoformat()
    return {k: sorted(p for p in v if p[0] >= start) for k, v in out.items()}


def fetch_ecb_fx() -> dict[str, Points]:
    return parse_ecb_fx(get("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml",
                            label="The ECB (exchange rates)"))


# --- Bundesbank ---------------------------------------------------------

# A date, a separator, then a number with either decimal mark. Heading lines
# and the "." that marks a holiday do not match.
_BBK_ROW = re.compile(r'^"?(\d{4}-\d{2}-\d{2})"?[;,]"?(-?\d+(?:[.,]\d+)?)', re.M)


def parse_bundesbank(raw: bytes) -> dict[str, Points]:
    rows = _BBK_ROW.findall(raw.decode("utf-8-sig", "replace"))
    if not rows:
        raise SourceError("The Bundesbank sent something other than the expected table")
    return {"WT1010": sorted((day, float(v.replace(",", "."))) for day, v in rows)}


def fetch_bundesbank() -> dict[str, Points]:
    """Daily yield of the current 10-year federal bond."""
    raw = get("https://api.statistiken.bundesbank.de/rest/data/BBSSY/"
              "D.REN.EUR.A630.000000WT1010.A",
              {"format": "bbk_csv", "startPeriod": _start().isoformat()}, "The Bundesbank")
    return parse_bundesbank(raw)


# --- Office for National Statistics -------------------------------------

# Monthly rows look like "2026 NOV","3.6". Yearly and quarterly rows do not match.
_ONS_ROW = re.compile(r'^"?(\d{4}) ([A-Z]{3})"?,"?(-?\d+(?:\.\d+)?)', re.M)


def parse_ons(raw: bytes) -> dict[str, Points]:
    rows = _ONS_ROW.findall(raw.decode("utf-8-sig", "replace"))
    if not rows:
        raise SourceError("The ONS sent something other than the expected table")
    points = [(datetime.strptime(f"{year} {month}", "%Y %b").date().isoformat(), float(value))
              for year, month, value in rows]
    return {"D7G7": sorted(p for p in points if p[0] >= _start().isoformat())}


def fetch_ons() -> dict[str, Points]:
    """UK consumer price inflation, year on year."""
    return parse_ons(get("https://www.ons.gov.uk/generator", {
        "format": "csv", "uri": "/economy/inflationandpriceindices/timeseries/d7g7/mm23"},
        "The ONS"))
