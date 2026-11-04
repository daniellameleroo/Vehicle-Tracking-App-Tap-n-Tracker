import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from the project root
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

POOL_CONFIG = {
    "minconn": 5,
    "maxconn": 10,
}

PG_DB_CONFIG = {
    "dsn": os.environ.get("DATABASE_URL"),
}
