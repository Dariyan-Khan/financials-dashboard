"""Company filings and reported figures from the SEC's EDGAR. No key, but it asks
automated readers for a contact email.

Everything is kept small: only the filings and figures the company page shows
are saved, not the SEC's full files, which run to several megabytes.
"""

import json
from datetime import date

from .. import config
from .http import SourceError, get

CACHE_TTL = 6 * 3600
REPORTS = {"10-Q": "quarter", "10-K": "year", "20-F": "year"}
HOW_MANY_REPORTS = 8

# What to look for, best first: companies tag the same idea differently.
_FIGURES = {
    "revenue": ["RevenuesNetOfInterestExpense", "Revenues",
                "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "Revenue"],
    "profit": ["NetIncomeLoss", "ProfitLossAttributableToOwnersOfParent", "ProfitLoss"],
    "eps": ["EarningsPerShareDiluted", "DilutedEarningsLossPerShare"],
}


def _json(url: str, label: str) -> dict:
    raw = get(url, label=label, final=(403, 404),
              headers={"User-Agent": f"financials-dashboard {config.SEC_CONTACT}"})
    try:
        return json.loads(raw)
    except ValueError as error:
        raise SourceError(f"{label} sent something other than data") from error


def parse_tickers(body: dict) -> dict[str, int]:
    return {row["ticker"]: row["cik_str"] for row in body.values()}


def fetch_tickers() -> dict[str, int]:
    return parse_tickers(_json("https://www.sec.gov/files/company_tickers.json",
                               "The SEC (company list)"))


def parse_filings(body: dict, cik: int) -> list[dict]:
    """Results, reports and event filings, newest first."""
    recent = body["filings"]["recent"]
    out = []
    for form, filed, period, items, accepted, number, document in zip(
            *(recent[k] for k in ("form", "filingDate", "reportDate", "items",
                                  "acceptanceDateTime", "accessionNumber", "primaryDocument")),
            strict=True):
        if form != "8-K" and form not in REPORTS:
            continue
        folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{number.replace('-', '')}"
        out.append({"form": form, "filed": filed, "period": period, "accepted": accepted,
                    "items": [i for i in items.split(",") if i], "number": number,
                    # An event filing's index also lists the press release.
                    "url": f"{folder}/{number}-index.htm" if form == "8-K"
                    else f"{folder}/{document}"})
    return sorted(out, key=lambda f: f["accepted"], reverse=True)


def _days(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _pair(rows: list[dict], filing: dict) -> tuple[float, float] | None:
    """A figure for the filing's own period, and for the same period a year before.

    Both come from the same filing, so they are on the same accounting basis and
    share splits do not distort them.
    """
    low, high = (80, 100) if REPORTS[filing["form"]] == "quarter" else (350, 380)
    now = before = None
    for row in rows:
        if (row.get("accn") != filing["number"] or "start" not in row
                or not low <= _days(row["start"], row["end"]) <= high):
            continue
        gap = _days(row["end"], filing["period"])
        if abs(gap) <= 7:
            now = row["val"]
        elif abs(gap - 365) <= 10:
            before = row["val"]
    return None if now is None or before is None else (now, before)


def figures(facts: dict, filing: dict) -> dict[str, dict]:
    tags = {tag: body["units"] for taxonomy in ("ifrs-full", "us-gaap")
            for tag, body in facts.get("facts", {}).get(taxonomy, {}).items()}
    out = {}
    for name, candidates in _FIGURES.items():
        for tag in candidates:
            found = next(((unit, pair) for unit, rows in tags.get(tag, {}).items()
                          if (pair := _pair(rows, filing))), None)
            if found:
                unit, (now, before) = found
                out[name] = {"now": now, "before": before, "currency": unit.split("/")[0]}
                break
    return out


def fetch_company(cik: int, name: str) -> dict:
    label = f"The SEC ({name})"
    filings = parse_filings(_json(f"https://data.sec.gov/submissions/CIK{cik:010}.json", label),
                            cik)
    reports = [f for f in filings if f["form"] in REPORTS][:HOW_MANY_REPORTS]
    if reports:
        facts = _json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json", label)
        reports = [f | {"figures": figures(facts, f)} for f in reports]
    return {"events": [f for f in filings if f["form"] == "8-K"], "reports": reports}
