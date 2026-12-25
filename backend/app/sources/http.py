"""One shared HTTP helper: polite to publishers, and retries refusals."""

import threading
import time

import httpx

from ..config import USER_AGENT

# FRED refuses bursts of requests, so never send it more than two at once.
_slots = threading.Semaphore(2)
RETRY_WAITS = (1.0, 3.0)


class SourceError(Exception):
    """A publisher could not be read. The message is safe to show in the UI."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def get(url: str, params: dict | None = None, label: str = "The source",
        headers: dict | None = None, final: tuple[int, ...] = (404,)) -> bytes:
    """Download a page. Statuses in `final` are not worth a second try."""
    problem, status = "did not answer", None
    for wait in (*RETRY_WAITS, None):
        try:
            with _slots:
                response = httpx.get(
                    url, params=params, timeout=30, follow_redirects=True,
                    headers={"User-Agent": USER_AGENT} | (headers or {}),
                )
            if response.status_code == 200:
                return response.content
            status = response.status_code
            problem = f"answered with status {response.status_code}"
            if response.status_code in final:
                break
        except httpx.HTTPError as error:
            # Only the type: the message can hold a private feed address.
            status, problem = None, f"could not be reached ({type(error).__name__})"
        if wait is not None:
            time.sleep(wait)
    raise SourceError(f"{label} {problem}", status)
