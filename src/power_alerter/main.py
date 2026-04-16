from __future__ import annotations

import logging

import uvicorn

from power_alerter.config import Settings


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    uvicorn.run(
        "power_alerter.app:app",
        host=settings.host,
        port=settings.port,
        log_level="info",
    )
