"""Logging setup: loguru to the console and to a daily file under %APPDATA%\\Peeky\\logs."""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from peeky.app.paths import app_data_dir


def setup_logging() -> Path:
    """Configure loguru: daily file under ``%APPDATA%\\Peeky\\logs``, keep 7 files."""
    log_dir = app_data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "peeky.log"

    logger.remove()
    if sys.stderr is not None:  # a windowed exe has no console
        logger.add(sys.stderr, level="INFO")
    logger.add(
        log_file,
        rotation="00:00",
        retention=7,
        encoding="utf-8",
        level="DEBUG",
    )
    logger.info("Logging to {}", log_file)
    return log_file
