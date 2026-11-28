"""Small shared helpers: keys, TLS, Deepgram socket, text normalising, timing."""
import os
import re
import ssl
import time
from pathlib import Path

from dotenv import dotenv_values
from websockets.asyncio.client import connect as ws_connect

BACKEND = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND / ".env"
AUDIO_DIR = BACKEND / "audio_cache"
LOG_FILE = BACKEND / "logs" / "latency.jsonl"
SAMPLE_RATE_OUT = 24000

try:
    import truststore  # python.org builds ship no CA file, so wss:// fails without it
    SSL_CTX = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
except ImportError:
    SSL_CTX = ssl.create_default_context()


def key(name: str) -> str:
    try:
        from app import config  # core's settings, when they exist
        value = getattr(config, name, None)
        if isinstance(value, str) and value:
            return value
    except ImportError:
        pass
    # Re-read .env so keys added after server start work without a restart.
    return os.getenv(name) or dotenv_values(ENV_FILE).get(name) or ""


def setting(name: str, default: str) -> str:
    return os.getenv(name) or dotenv_values(ENV_FILE).get(name) or default


def err_text(e: Exception) -> str:
    # OpenAI's 401 message echoes part of the key; keep it off the phones and the console.
    return re.sub(r"sk-\S+", "sk-…", str(e))[:200]


def since_ms(t0: float) -> int:
    return round((time.perf_counter() - t0) * 1000)


def ms_after(t0: float, at: float | None) -> int | None:
    return None if at is None else round((at - t0) * 1000)


def norm(text: str) -> str:
    # Interim and final sentence count as the same if only case, spacing or punctuation differ.
    return " ".join(re.sub(r"[^\w\s]", "", text.lower()).split())


def dg_connect(url: str):
    return ws_connect(url, additional_headers={"Authorization": f"Token {key('DEEPGRAM_API_KEY')}"},
                      ssl=SSL_CTX if url.startswith("wss:") else None, max_size=None)


def log(msg: str):
    print(msg, flush=True)
