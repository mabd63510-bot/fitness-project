"""Settings from .env. Real environment variables win over the file."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

BOT1_MODEL = os.getenv("BOT1_MODEL") or "qwen3-vl:4b-instruct"
OLLAMA_URL = os.getenv("OLLAMA_URL") or "http://127.0.0.1:11434"
REQUIRE_APPROVAL = os.getenv("REQUIRE_APPROVAL", "true").strip().lower() == "true"
SESSION_SECRET = os.getenv("SESSION_SECRET") or secrets.token_hex(32)
UPLOAD_DIR = ROOT / "uploads"

MYSQL = {
    "host": os.getenv("MYSQL_HOST") or "127.0.0.1",
    "port": int(os.getenv("MYSQL_PORT") or 3306),
    "user": os.getenv("MYSQL_USER") or "root",
    "password": os.getenv("MYSQL_PASSWORD") or "",
}
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE") or "fitness"
