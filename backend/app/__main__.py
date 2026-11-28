"""Start the backend: backend/.venv/bin/python -m app"""
import logging

import uvicorn

from app import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

from app.main import app  # noqa: E402  (after logging is set up, so import-time warnings show)

uvicorn.run(app, host=config.HOST, port=config.PORT)
