"""config.yaml loading and validation, and the season window."""

from datetime import date

import pytest
import yaml

from mlbmodel.config import (
    DEFAULT_CONFIG_PATH,
    REQUIRED,
    ConfigError,
    load_config,
    season_window,
)


@pytest.fixture
def raw_config():
    return yaml.safe_load(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))


def write(tmp_path, data):
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_repo_config_loads():
    config = load_config()
    for key in REQUIRED:
        config.get(key)  # every required key is present


def test_repo_config_values_match_spec_defaults():
    config = load_config()
    assert config.get("seasons.completed_seasons") == 6
    assert config.get("sync.lookback_days") == 3
    assert config.get("model.random_seed") == 42
    assert config.get("retrain.gate_window_days") == 14
    assert config.get("simulation.n_simulations") == 10000
    assert config.get("report.required_edge") == 0.05
    assert config.get("features.recent_form_windows_days") == [7, 15, 30]


def test_eight_outcome_classes_with_walk_and_hbp_split():
    classes = load_config().get("model.outcome_classes")
    assert len(classes) == 8
    assert "walk" in classes and "hit_by_pitch" in classes
    assert "walk_hbp" not in classes


def test_paths_resolve_against_config_folder(tmp_path, raw_config):
    config = load_config(write(tmp_path, raw_config))
    assert config.path("database") == (tmp_path / "data" / "mlb.duckdb").resolve()


@pytest.mark.parametrize("key", sorted(REQUIRED))
def test_missing_setting_is_named(tmp_path, raw_config, key):
    *parents, leaf = key.split(".")
    node = raw_config
    for part in parents:
        node = node[part]
    del node[leaf]
    with pytest.raises(ConfigError, match=key.replace(".", r"\.")):
        load_config(write(tmp_path, raw_config))


def test_bool_is_not_accepted_as_int(tmp_path, raw_config):
    raw_config["sync"]["lookback_days"] = True
    with pytest.raises(ConfigError, match="sync.lookback_days"):
        load_config(write(tmp_path, raw_config))


def test_wrong_type_is_named(tmp_path, raw_config):
    raw_config["report"]["required_edge"] = "five percent"
    with pytest.raises(ConfigError, match="report.required_edge"):
        load_config(write(tmp_path, raw_config))


def test_fraction_out_of_range(tmp_path, raw_config):
    raw_config["report"]["required_edge"] = 5
    with pytest.raises(ConfigError, match="between 0 and 1"):
        load_config(write(tmp_path, raw_config))


def test_non_positive_count(tmp_path, raw_config):
    raw_config["seasons"]["completed_seasons"] = 0
    with pytest.raises(ConfigError, match="at least 1"):
        load_config(write(tmp_path, raw_config))


def test_duplicate_outcome_classes(tmp_path, raw_config):
    raw_config["model"]["outcome_classes"].append("single")
    with pytest.raises(ConfigError, match="unique"):
        load_config(write(tmp_path, raw_config))


def test_invalid_yaml(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("seasons: [unclosed", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid YAML"):
        load_config(path)


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "missing.yaml")


# Season window. Dates here are test fixtures; the code itself has no years.

def _window(today):
    start = date(today.year, 3, 26)
    end = date(today.year, 9, 28)
    return season_window(today, 6, start, end)


def test_off_season_after_the_season_includes_this_year():
    # The spec's first load: 2021 to 2026, run in December 2026.
    assert _window(date(2026, 12, 10)) == [2021, 2022, 2023, 2024, 2025, 2026]


def test_in_season_adds_the_current_season():
    assert _window(date(2027, 6, 1)) == [2021, 2022, 2023, 2024, 2025, 2026, 2027]


def test_before_opening_day_counts_back_from_last_year():
    assert _window(date(2027, 2, 15)) == [2021, 2022, 2023, 2024, 2025, 2026]


def test_opening_and_closing_day_are_in_season():
    assert _window(date(2027, 3, 26))[-1] == 2027
    assert _window(date(2027, 9, 28))[-1] == 2027


def test_season_dates_must_be_this_year():
    with pytest.raises(ValueError):
        season_window(date(2027, 6, 1), 6, date(2026, 3, 26), date(2026, 9, 28))
