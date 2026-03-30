import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
# http://, https://, socks5:// — см. https://pypi.org/project/aiohttp-socks/
PROXY_URL = os.getenv("PROXY_URL", "").strip()
TZ = os.getenv("TZ", "Asia/Novosibirsk").strip()
DAILY_REPORT_HOUR = int(os.getenv("DAILY_REPORT_HOUR", "22"))
DAILY_REPORT_MINUTE = int(os.getenv("DAILY_REPORT_MINUTE", "0"))

_root = Path(__file__).resolve().parent.parent
_default_db = _root / "marina.db"
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(_default_db))).expanduser()

_raw_ids = os.getenv("ALLOWED_USER_IDS", "").strip()
ALLOWED_USER_IDS: frozenset[int] = frozenset(
    int(x.strip()) for x in _raw_ids.split(",") if x.strip().isdigit()
)
