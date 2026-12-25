"""All settings come from environment variables (Secret Manager in Cloud Run, .env locally)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFERENCE_DIR = ROOT / "reference"

# Broad on purpose: many sellers do not know the item is Alessi/Twergi.
SEARCH_QUERIES = [
    "twergi grater",
    "alessi grater",
    "alessi twergi",
    "alessi cheese grater wood",
    "cheese grater wooden box drawer",
    "pear wood cheese grater",
    "italian cheese grater box drawer",
    "vintage wooden grater box drawer",
    "parmesan grater wood drawer",
    "grattugia alessi",
]


def env(name: str, default: str = "") -> str:
    value = os.environ.get(name, default).strip()
    return "" if value == "-" else value  # "-" is the placeholder deploy/setup.sh stores for a skipped secret


ZIP_CODE = env("ZIP_CODE")                      # used for eBay shipping context
FB_LOCATION_SLUG = env("FB_LOCATION_SLUG")      # e.g. "la"; Facebook Marketplace city slug
MODEL = env("MATCH_MODEL", "claude-haiku-5-5")
MAX_IMAGES_PER_LISTING = int(env("MAX_IMAGES_PER_LISTING", "4"))
MAX_NEW_LISTINGS_PER_RUN = int(env("MAX_NEW_LISTINGS_PER_RUN", "400"))  # cost guard
HEARTBEAT_WEEKDAY = int(env("HEARTBEAT_WEEKDAY", "0"))  # 0 = Monday
STORE = env("STORE", "firestore")               # "firestore" | "local"
DRY_RUN = env("DRY_RUN") == "1"                 # print instead of emailing
