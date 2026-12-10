"""Logging to the console and a daily log file, plus logs/last_run.json.

The double-click launchers read last_run.json to find the report to open or the
log to point at, so they never need their own date logic.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

LOGGER_NAME = "mlbmodel"
LAST_RUN_FILE = "last_run.json"


def setup_logging(logs_dir: Path) -> Path:
    """Send log records to the console and logs/mlbmodel_YYYYMMDD.log.

    Returns the log file path.
    """
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / f"mlbmodel_{datetime.now():%Y%m%d}.log"

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logger.addHandler(file_handler)
    logger.addHandler(console)
    return log_file


def write_last_run(
    logs_dir: Path,
    *,
    command: str,
    status: str,
    log_file: Path | None,
    report_html: Path | None = None,
    message: str = "",
) -> Path:
    """Record the outcome of this run for the launchers. status: ok or failed."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "command": command,
        "status": status,
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        "log_file": str(log_file) if log_file else "",
        "report_html": str(report_html) if report_html else "",
        "message": message,
    }
    path = logs_dir / LAST_RUN_FILE
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path
