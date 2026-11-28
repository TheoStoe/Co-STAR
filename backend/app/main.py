"""The FastAPI app: REST routes (core) and the WebSocket router (voice)."""
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import rest
from app.auth import AuthenticationMiddleware, router as auth_router

log = logging.getLogger("costar")

app = FastAPI(title="Co-Star backend")
app.add_middleware(AuthenticationMiddleware)
app.include_router(auth_router)
app.include_router(rest.router)
app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent.parent / "static", check_dir=False), name="static")

try:
    from app.voice import router as voice_router
except ImportError as e:
    if e.name not in ("app.voice", "app.cases"):  # a missing pip package inside voice is a real error
        raise
    log.warning("app.voice is not there yet (%s): starting without the WebSocket", e.name)
else:
    app.include_router(voice_router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # API.md: every error is {"detail": "..."}; FastAPI would send a list here.
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first.get("loc", ()) if p != "body")
    return JSONResponse({"detail": f"{where}: {first.get('msg', 'invalid')}"}, status_code=422)
