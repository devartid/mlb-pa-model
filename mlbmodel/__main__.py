"""Command entry point: python -m mlbmodel <command>.

`update` is the only command needed in normal use; the others exist for
debugging and backtests. Commands not built yet stop with exit code 2 and say
which milestone builds them, so nothing silently does nothing.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from mlbmodel import __version__
from mlbmodel.config import LOGS_DIR, ConfigError, load_config
from mlbmodel.logs import LOGGER_NAME, setup_logging, write_last_run

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_NOT_BUILT = 2

# Command -> (help text, milestone that builds it).
COMMANDS: dict[str, tuple[str, int]] = {
    "update": ("Sync games, refresh features, retrain if due, score today's slate", 11),
    "ingest": ("Sync completed games only", 2),
    "features": ("Rebuild the as-of feature tables", 4),
    "retrain": ("Train a challenger model and run the gate", 11),
    "predict": ("Score a slate with the live model", 11),
    "backtest": ("Walk-forward evaluation over a date range", 5),
    "status": ("Cursor, pending games, live model version, last metrics", 2),
    "preseason": ("Start-of-season refresh (runs automatically inside update)", 11),
    "doctor": ("Full health check (runs automatically when update fails)", 11),
}


class NotBuiltYet(Exception):
    """A command that a later milestone builds."""


def _iso_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected a date as YYYY-MM-DD, got {text!r}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m mlbmodel",
        description="MLB plate-appearance model. Normal use needs only `update`.",
    )
    parser.add_argument("--version", action="version", version=f"mlbmodel {__version__}")
    parser.add_argument(
        "--config", type=Path, default=None, help="path to config.yaml (default: repo root)"
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    parsers = {name: sub.add_parser(name, help=text) for name, (text, _) in COMMANDS.items()}

    parsers["update"].add_argument(
        "--force-retrain", action="store_true", help="retrain and re-tune even if not due"
    )
    parsers["retrain"].add_argument(
        "--force", action="store_true", help="run a full re-tune even if not due"
    )
    parsers["predict"].add_argument(
        "--date", type=_iso_date, default=None, help="slate date YYYY-MM-DD (default: today)"
    )
    parsers["backtest"].add_argument("--start", type=_iso_date, required=True, help="YYYY-MM-DD")
    parsers["backtest"].add_argument("--end", type=_iso_date, required=True, help="YYYY-MM-DD")
    return parser


def run_command(args: argparse.Namespace) -> None:
    _, milestone = COMMANDS[args.command]
    raise NotBuiltYet(f"`{args.command}` is not built yet; it arrives in milestone {milestone}.")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        write_last_run(LOGS_DIR, command=args.command, status="failed", log_file=None,
                       message=str(exc))
        return EXIT_FAILED

    logs_dir = LOGS_DIR
    log_file = setup_logging(logs_dir)
    log = logging.getLogger(LOGGER_NAME)
    log.info("mlbmodel %s: %s", __version__, args.command)

    try:
        run_command(args)
    except NotBuiltYet as exc:
        log.error("%s", exc)
        write_last_run(logs_dir, command=args.command, status="failed", log_file=log_file,
                       message=str(exc))
        return EXIT_NOT_BUILT
    except Exception as exc:
        # Not swallowed: the full traceback goes to the log, the run exits non-zero.
        log.exception("`%s` failed: %s", args.command, exc)
        write_last_run(logs_dir, command=args.command, status="failed", log_file=log_file,
                       message=f"{type(exc).__name__}: {exc}")
        return EXIT_FAILED

    write_last_run(logs_dir, command=args.command, status="ok", log_file=log_file)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
