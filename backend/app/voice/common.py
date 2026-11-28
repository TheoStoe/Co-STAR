"""Small shared helpers: keys, TLS, Deepgram socket, text normalising, timing."""
import re
import time

from websockets.asyncio.client import connect as ws_connect

from app import config

BACKEND = config.BACKEND_DIR
AUDIO_DIR = BACKEND / "audio_cache"
LOG_FILE = BACKEND / "logs" / "latency.jsonl"
SAMPLE_RATE_OUT = 24000
SSL_CTX = config.SSL_CTX
key = config.key  # re-reads .env, so keys added after start work without a restart


def setting(name: str, default: str) -> str:
    return config.key(name) or default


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


def is_echo(text: str, spoken: str, match: float = 0.7) -> bool:
    """True when (nearly) all words heard are words being played: the mic heard a speaker, not a person."""
    words = norm(text).split()
    if not words:
        return True
    own = set(norm(spoken).split())
    return bool(own) and sum(w in own for w in words) / len(words) >= match


def dg_connect(url: str):
    return ws_connect(url, additional_headers={"Authorization": f"Token {key('DEEPGRAM_API_KEY')}"},
                      ssl=SSL_CTX if url.startswith("wss:") else None, max_size=None)


def log(msg: str):
    print(msg, flush=True)
