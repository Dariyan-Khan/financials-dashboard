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


def get(url: str, params: dict | None = None, label: str = "The source") -> bytes:
    problem = "did not answer"
    for wait in (*RETRY_WAITS, None):
        try:
            with _slots:
                response = httpx.get(
                    url, params=params, timeout=30, follow_redirects=True,
                    headers={"User-Agent": USER_AGENT},
                )
            if response.status_code == 200:
                return response.content
            problem = f"answered with status {response.status_code}"
            if response.status_code == 404:
                break
        except httpx.HTTPError as error:
            # Only the type: the message can hold a private feed address.
            problem = f"could not be reached ({type(error).__name__})"
        if wait is not None:
            time.sleep(wait)
    raise SourceError(f"{label} {problem}")
