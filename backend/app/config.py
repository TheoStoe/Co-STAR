"""Settings: keys from backend/.env, paths and model names. Everything can be overridden by an env variable."""
import os
import ssl
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"
load_dotenv(ENV_FILE)

HOST = os.getenv("COSTAR_HOST", "0.0.0.0")
PORT = int(os.getenv("COSTAR_PORT", "8100"))

SCORING_MODEL = os.getenv("COSTAR_SCORING_MODEL", "claude-opus-5-5")  # pass 1: role-play transcript
SCORING = os.getenv("COSTAR_SCORING", "legacy")  # legacy: checklist per case; rubric: the 32-point rubric
DEBRIEF_SCORING_MODEL = os.getenv("COSTAR_DEBRIEF_SCORING_MODEL", "claude-haiku-5-5")  # pass 2: debrief reasons

try:
    import truststore  # python.org builds ship no CA file, so wss:// fails without it
    SSL_CTX = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
except ImportError:
    SSL_CTX = ssl.create_default_context()


def key(name: str) -> str:
    # Re-read .env so keys added after server start work without a restart.
    return os.getenv(name) or dotenv_values(ENV_FILE).get(name) or ""


def db_path() -> Path:
    # A function, not a constant, so tests can point COSTAR_DB at a temp file after import.
    return Path(os.getenv("COSTAR_DB") or BACKEND_DIR / "costar.db")


def demo_history() -> bool:
    return os.getenv("COSTAR_DEMO_HISTORY", "1") != "0"
