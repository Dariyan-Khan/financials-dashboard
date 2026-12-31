"""Disk cache. Old data is served at once while a fresh copy downloads."""

import json
import threading
import time
from collections.abc import Callable
from typing import Any

from . import config
from .sources.http import SourceError

_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()
_parsed: dict[str, tuple[tuple[str, int], tuple[float, Any]]] = {}  # files already read
_failed: dict[str, tuple[float, str]] = {}
FAILURE_PAUSE = 120  # seconds before a failed source is tried again


def _lock(key: str) -> threading.Lock:
    with _guard:
        return _locks.setdefault(key, threading.Lock())


def _path(key: str):
    return config.CACHE_DIR / f"{key}.json"


def _read(key: str) -> tuple[float, Any] | None:
    path = _path(key)
    try:
        stamp = (str(path), path.stat().st_mtime_ns)
        if key in _parsed and _parsed[key][0] == stamp:
            return _parsed[key][1]
        saved = json.loads(path.read_text())
        _parsed[key] = (stamp, (saved["at"], saved["data"]))
        return _parsed[key][1]
    except (OSError, ValueError, KeyError):
        return None


def _refresh(key: str, fetch: Callable[[], Any]) -> None:
    """Download and save. The caller holds the lock."""
    try:
        data = fetch()
    except SourceError as error:
        _failed[key] = (time.time(), str(error))
        return
    except Exception as error:  # one broken source must not take down the page
        _failed[key] = (time.time(), f"{key} could not be read ({type(error).__name__})")
        return
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    temporary = _path(key).with_suffix(".tmp")
    temporary.write_text(json.dumps({"at": time.time(), "data": data}))
    temporary.replace(_path(key))
    _failed.pop(key, None)


def _recently_failed(key: str) -> bool:
    return key in _failed and time.time() - _failed[key][0] < FAILURE_PAUSE


def expire(key: str) -> None:
    """Make the saved copy count as old, so that the next load replaces it."""
    with _lock(key):
        if saved := _read(key):
            temporary = _path(key).with_suffix(".tmp")
            temporary.write_text(json.dumps({"at": 0, "data": saved[1]}))
            temporary.replace(_path(key))
        _failed.pop(key, None)


def load(key: str, fetch: Callable[[], Any],
         ttl: int | None = None, wait: bool = False) -> tuple[Any | None, str | None]:
    """Return (data, problem). Either, both or neither can be None.

    With wait, an old copy is replaced before answering instead of afterwards.
    """
    ttl = config.CACHE_TTL if ttl is None else ttl
    lock = _lock(key)
    saved = _read(key)
    if saved is None:
        with lock:  # nothing to show yet, so wait for the first download
            saved = _read(key)
            if saved is None and not _recently_failed(key):
                _refresh(key, fetch)
                saved = _read(key)
    elif wait and time.time() - saved[0] > ttl:
        with lock:
            saved = _read(key) or saved
            if time.time() - saved[0] > ttl and not _recently_failed(key):
                _refresh(key, fetch)
                saved = _read(key) or saved
    elif (time.time() - saved[0] > ttl and not _recently_failed(key)
          and lock.acquire(blocking=False)):
        def work() -> None:
            try:
                _refresh(key, fetch)
            finally:
                lock.release()
        threading.Thread(target=work, daemon=True).start()
    problem = _failed.get(key)
    return (saved[1] if saved else None), (problem[1] if problem else None)
