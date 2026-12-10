"""Load and validate config.yaml, and work out seasons from today's date.

A missing or wrongly typed setting stops the run with an error that names it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from mlbmodel import REPO_ROOT

DEFAULT_CONFIG_PATH = REPO_ROOT / "config.yaml"
# Fixed (not configurable) so the launchers always find logs/last_run.json.
LOGS_DIR = REPO_ROOT / "logs"


class ConfigError(Exception):
    """config.yaml is missing, unreadable, or has a missing or invalid setting."""


# Every required setting: dotted key -> allowed type(s).
# bool is checked before int/float because bool is a subclass of int.
REQUIRED: dict[str, type | tuple[type, ...]] = {
    "seasons.completed_seasons": int,
    "sync.lookback_days": int,
    "model.random_seed": int,
    "model.outcome_classes": list,
    "retrain.refit_every_days": int,
    "retrain.retune_every_days": int,
    "retrain.talent_refit_every_days": int,
    "retrain.gate_window_days": int,
    "features.recent_form_windows_days": list,
    "simulation.n_simulations": int,
    "report.required_edge": (int, float),
    "data_quality.max_unknown_event_fraction": (int, float),
    "weather.indoor_temperature_c": (int, float),
    "weather.indoor_relative_humidity": (int, float),
    "weather.roof_closed_below_f": (int, float),
    "weather.roof_closed_if_rain_forecast": bool,
    "odds.api_key_env": str,
    "paths.data_dir": str,
    "paths.database": str,
    "paths.reports_dir": str,
    "paths.models_dir": str,
}

POSITIVE_INTS = {
    "seasons.completed_seasons",
    "sync.lookback_days",
    "retrain.refit_every_days",
    "retrain.retune_every_days",
    "retrain.talent_refit_every_days",
    "retrain.gate_window_days",
    "simulation.n_simulations",
}

FRACTIONS = {
    "report.required_edge",
    "data_quality.max_unknown_event_fraction",
    "weather.indoor_relative_humidity",
}


@dataclass(frozen=True)
class Config:
    """Validated settings. `raw` holds the parsed YAML; paths are absolute."""

    raw: dict[str, Any]
    root: Path

    def get(self, dotted_key: str) -> Any:
        return _lookup(self.raw, dotted_key)

    def path(self, name: str) -> Path:
        """An entry under `paths:`, resolved against the repo root."""
        return (self.root / self.get(f"paths.{name}")).resolve()


def _lookup(data: dict[str, Any], dotted_key: str) -> Any:
    node: Any = data
    for part in dotted_key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise ConfigError(f"config.yaml is missing the setting '{dotted_key}'")
        node = node[part]
    return node


def _check_type(key: str, value: Any, expected: type | tuple[type, ...]) -> None:
    allowed = expected if isinstance(expected, tuple) else (expected,)
    if isinstance(value, bool) and bool not in allowed:
        ok = False
    else:
        ok = isinstance(value, allowed)
    if not ok:
        names = " or ".join(t.__name__ for t in allowed)
        raise ConfigError(
            f"config.yaml setting '{key}' must be {names}, got {type(value).__name__}: {value!r}"
        )


def validate(raw: Any) -> None:
    if not isinstance(raw, dict):
        raise ConfigError("config.yaml must be a mapping of settings")
    for key, expected in REQUIRED.items():
        value = _lookup(raw, key)
        _check_type(key, value, expected)
        if key in POSITIVE_INTS and value < 1:
            raise ConfigError(f"config.yaml setting '{key}' must be at least 1, got {value}")
        if key in FRACTIONS and not 0 <= value <= 1:
            raise ConfigError(f"config.yaml setting '{key}' must be between 0 and 1, got {value}")

    classes = raw["model"]["outcome_classes"]
    if len(classes) != len(set(classes)) or not all(isinstance(c, str) for c in classes):
        raise ConfigError("config.yaml 'model.outcome_classes' must be unique strings")
    windows = raw["features"]["recent_form_windows_days"]
    if not windows or not all(isinstance(w, int) and not isinstance(w, bool) and w > 0 for w in windows):
        raise ConfigError(
            "config.yaml 'features.recent_form_windows_days' must be a list of positive integers"
        )


def load_config(path: Path | str | None = None) -> Config:
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    if not config_path.is_file():
        raise ConfigError(f"config file not found: {config_path}")
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"config file is not valid YAML: {config_path}\n{exc}") from exc
    validate(raw)
    return Config(raw=raw, root=config_path.resolve().parent)


def season_window(
    today: date,
    completed_seasons: int,
    regular_season_start: date,
    regular_season_end: date,
) -> list[int]:
    """Seasons to keep: the last `completed_seasons` completed regular seasons,
    plus the current one if it is under way.

    `regular_season_start` and `regular_season_end` are the regular-season dates
    for today's calendar year (from the Stats API seasons endpoint, wired up in
    milestone 2). No year is hard-coded: everything counts back from `today`.
    """
    if completed_seasons < 1:
        raise ValueError("completed_seasons must be at least 1")
    if regular_season_start.year != today.year or regular_season_end.year != today.year:
        raise ValueError("regular-season dates must be for today's calendar year")
    if regular_season_end < regular_season_start:
        raise ValueError("regular-season end is before its start")

    if today > regular_season_end:
        last_completed, current = today.year, None
    elif today >= regular_season_start:
        last_completed, current = today.year - 1, today.year
    else:
        last_completed, current = today.year - 1, None

    seasons = list(range(last_completed - completed_seasons + 1, last_completed + 1))
    if current is not None:
        seasons.append(current)
    return seasons
