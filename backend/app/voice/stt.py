"""One Deepgram Flux stream: microphone frames in, TurnInfo events out."""
import asyncio
import json
import os
import time

from websockets.exceptions import ConnectionClosed

from app.voice.common import dg_connect, log

STT_URL = os.getenv("DEEPGRAM_STT_URL", "wss://api.deepgram.com/v2/listen")
EOT_THRESHOLD = 0.6  # default 0.7; lower ends a turn sooner, so two people who answer fast are merged into one turn less often
EAGER_EOT_THRESHOLD = 0.4  # EagerEndOfTurn is where a trailing question without "?" gets classified
STT_QUERY = (f"?model=flux-general-en&encoding=linear16&sample_rate=16000"
             f"&eot_threshold={EOT_THRESHOLD}&eager_eot_threshold={EAGER_EOT_THRESHOLD}")
BYTES_PER_SEC = 32000  # 16 kHz, 16-bit, mono
MAX_PENDING = 150  # 12 s of 80 ms frames kept while the socket opens


class Flux:
    """Frames sent before the socket is open are buffered and sent first. A dropped stream is `dead`; the owner opens a new one."""

    def __init__(self, on_turn, on_error):
        self.on_turn = on_turn  # async (message, t0)
        self.on_error = on_error  # async (text)
        self.ws = None
        self.pending: list[bytes] = []
        self.audio_bytes = 0
        self.closed = False
        self.dead = False
        self.task: asyncio.Task | None = None

    async def open(self):
        try:
            ws = await dg_connect(STT_URL + STT_QUERY)
        except Exception as e:
            self.dead = True
            return await self.on_error(f"Could not connect to Deepgram Flux: {e}")
        if self.closed:
            await ws.close()
            return
        try:
            while self.pending:  # no await between the last frame and setting self.ws, so the order holds
                f = self.pending.pop(0)
                await ws.send(f)
                self.audio_bytes += len(f)
        except ConnectionClosed:
            self.dead = True
            return
        self.ws = ws
        self.task = asyncio.create_task(self.reader(ws))

    async def send(self, data: bytes):
        if self.ws is None:
            if len(self.pending) < MAX_PENDING:
                self.pending.append(data)
            return
        try:
            await self.ws.send(data)
            self.audio_bytes += len(data)
        except ConnectionClosed:
            self.dead = True

    def eot_delay_ms(self, m: dict) -> int | None:
        """How long Flux took to decide the turn ended: audio sent minus end of the last word."""
        words = m.get("words") or []
        end = words[-1].get("end") if words else None
        if end is None:
            end = m.get("audio_window_end")
        return round((self.audio_bytes / BYTES_PER_SEC - float(end)) * 1000) if end is not None else None

    async def reader(self, ws):
        try:
            async for raw in ws:
                t0 = time.perf_counter()
                if isinstance(raw, bytes):
                    continue
                m = json.loads(raw)
                kind = m.get("type")
                if kind == "Error":
                    await self.on_error(f"Deepgram STT error: {m.get('code')} {m.get('description')}")
                elif kind == "Warning":
                    log(f"flux warning: {m.get('code')} {m.get('description')}")
                elif kind == "TurnInfo":
                    try:
                        await self.on_turn(m, t0)
                    except Exception as e:  # one bad event must not end the stream
                        log(f"flux handler error: {e!r}")
        except ConnectionClosed:
            pass
        self.dead = True
        if not self.closed:
            log("flux stream closed; the next audio frame opens a new one")

    async def close(self):
        self.closed = True
        ws, self.ws = self.ws, None
        if ws:
            try:
                await ws.send(json.dumps({"type": "CloseStream"}))
                await ws.close()
            except Exception:
                pass
        if self.task and self.task is not asyncio.current_task():
            self.task.cancel()
