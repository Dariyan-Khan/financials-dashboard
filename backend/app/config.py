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
FT_MYFT_RSS_URL = os.getenv("FT_MYFT_RSS_URL", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CHAT_MODEL = os.getenv("CHAT_MODEL") or "claude-sonnet-5-6"
CHAT_DAILY_LIMIT = int(os.getenv("CHAT_DAILY_LIMIT") or "100")
ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "")
API_NINJAS_KEY = os.getenv("API_NINJAS_KEY", "")
TIINGO_API_KEY = os.getenv("TIINGO_API_KEY", "")
# The SEC serves automated readers only if they give a contact email address.
SEC_CONTACT = os.getenv("SEC_CONTACT", "")
HISTORY_DAYS = 3 * 365
USER_AGENT = "financials-dashboard/0.1 (personal markets dashboard)"
