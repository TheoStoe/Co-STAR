"""One warm Deepgram Aura-2 socket. One owner at a time gets the audio; a new owner clears the old one."""
import asyncio
import json
import os
import re

from websockets.exceptions import ConnectionClosed
from websockets.protocol import State

from app.voice.common import SAMPLE_RATE_OUT, dg_connect, log

TTS_URL = os.getenv("DEEPGRAM_TTS_URL", "wss://api.deepgram.com/v1/speak")


def speakable(text: str) -> str:
    return re.sub(r"(\d+)/10\b", r"\1 out of 10", text)  # Aura-2 reads "7/10" as "seven ten"


class Owner:
    """Receives the audio of one utterance. `end` is called once: after the last Flushed, on clear, or when the socket drops."""

    async def audio(self, data: bytes): ...

    async def end(self): ...


class Tts:
    def __init__(self, model: str, speed: str, on_error):
        self.query = f"?model={model}&encoding=linear16&sample_rate={SAMPLE_RATE_OUT}&speed={speed}"
        self.on_error = on_error
        self.ws = None
        self.owner: Owner | None = None
        self.flushes = 0  # Flush sent for the owner and not yet Flushed
        self.final = False  # the owner sent its last text
        self.discard = False  # True between our Clear and Deepgram's Cleared
        self.lock = asyncio.Lock()  # holding it keeps a newer utterance from interleaving its audio with ours
        self.task: asyncio.Task | None = None
        self.closed = False

    async def connect(self):
        ws = await dg_connect(TTS_URL + self.query)
        self.ws, self.owner, self.discard, self.flushes = ws, None, False, 0
        self.task = asyncio.create_task(self.reader(ws))

    async def ensure(self):
        if self.ws is None or self.ws.state is not State.OPEN:
            await self.connect()  # counted in this utterance's latency on purpose

    async def begin(self, owner: Owner):
        """Makes `owner` the receiver of the next audio (call with lock held); stops what is still playing."""
        await self.stop_current()
        self.owner, self.flushes, self.final = owner, 0, False

    async def say(self, text: str):
        await self.ws.send(json.dumps({"type": "Speak", "text": speakable(text)}))
        await self.ws.send(json.dumps({"type": "Flush"}))
        self.flushes += 1

    async def finish(self, owner: Owner):
        """The owner sent its last text; it ends at the last Flushed (or now, if all came already)."""
        if self.owner is not owner:
            return
        self.final = True
        if self.flushes <= 0:
            self.owner = None
            await owner.end()

    async def stop_current(self):
        """Stops the audio still coming from Deepgram, if any."""
        old, self.owner = self.owner, None
        if old is None:
            return
        if self.ws is not None:
            self.discard = True
            try:
                await self.ws.send(json.dumps({"type": "Clear"}))
            except ConnectionClosed:
                pass  # reader handles the drop
        await old.end()

    async def reader(self, ws):
        try:
            async for msg in ws:
                o = self.owner
                if isinstance(msg, bytes):
                    if o is not None and not self.discard:
                        await o.audio(msg)
                    continue
                m = json.loads(msg)
                kind = m.get("type")
                if kind == "Cleared":
                    self.discard = False
                elif kind == "Flushed" and o is not None and not self.discard:
                    self.flushes -= 1
                    if self.final and self.flushes <= 0:
                        self.owner = None
                        await o.end()
                elif kind in ("Warning", "Error"):
                    await self.on_error(f"Deepgram TTS {kind.lower()}: {m.get('code')} {m.get('description')}")
        except ConnectionClosed:
            pass
        if self.ws is ws:  # dropped by Deepgram, not by us: the next utterance reconnects
            o, self.ws, self.owner = self.owner, None, None
            if o is not None:
                await o.end()
            if not self.closed:
                log("tts socket closed; will reconnect on next utterance")

    async def close(self):
        self.closed = True
        ws, self.ws = self.ws, None
        if ws:
            try:
                await ws.send(json.dumps({"type": "Close"}))
                await ws.close()
            except Exception:
                pass
        if self.task:
            self.task.cancel()
