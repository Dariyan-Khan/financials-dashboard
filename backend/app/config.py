"""Settings, read from the environment (and backend/.env if it exists)."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()

DEMO = os.getenv("DEMO", "0") == "1"
CACHE_TTL = int(os.getenv("CACHE_TTL", "3600"))
CACHE_DIR = Path(os.getenv("CACHE_DIR", str(ROOT / ".cache")))
# Things that cannot be downloaded again, such as the daily value of the account.
DATA_DIR = Path(os.getenv("DATA_DIR", str(ROOT / ".data")))
T212_API_KEY = os.getenv("T212_API_KEY", "")
T212_API_SECRET = os.getenv("T212_API_SECRET", "")
ALPHAVANTAGE_API_KEY = os.getenv("ALPHAVANTAGE_API_KEY", "")
FT_MYFT_RSS_URL = os.getenv("FT_MYFT_RSS_URL", "")
HISTORY_DAYS = 3 * 365
USER_AGENT = "financials-dashboard/0.1 (personal markets dashboard)"
