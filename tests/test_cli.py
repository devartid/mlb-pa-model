"""The command entry point: parsing, unbuilt commands, config errors, last_run.json."""

import json
import subprocess
import sys

import pytest

import mlbmodel.__main__ as cli
from mlbmodel import REPO_ROOT, __version__


@pytest.fixture(autouse=True)
def tmp_logs(tmp_path, monkeypatch):
    """Keep test runs out of the repo's logs/ folder."""
    logs = tmp_path / "logs"
    monkeypatch.setattr(cli, "LOGS_DIR", logs)
    return logs


def read_last_run(logs):
    return json.loads((logs / "last_run.json").read_text(encoding="utf-8"))


def test_help_exits_cleanly(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for command in cli.COMMANDS:
        assert command in out


def test_version_via_python_dash_m():
    result = subprocess.run(
        [sys.executable, "-m", "mlbmodel", "--version"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    assert __version__ in result.stdout


def test_unknown_command_is_an_error():
    with pytest.raises(SystemExit) as exc:
        cli.main(["bogus"])
    assert exc.value.code == 2


def test_no_command_is_an_error():
    with pytest.raises(SystemExit) as exc:
        cli.main([])
    assert exc.value.code == 2


@pytest.mark.parametrize("command", sorted(cli.COMMANDS))
def test_unbuilt_commands_fail_loudly(command, tmp_logs):
    argv = [command]
    if command == "backtest":
        argv += ["--start", "2000-01-01", "--end", "2000-01-02"]
    code = cli.main(argv)
    assert code == cli.EXIT_NOT_BUILT

    _, milestone = cli.COMMANDS[command]
    last_run = read_last_run(tmp_logs)
    assert last_run["command"] == command
    assert last_run["status"] == "failed"
    assert f"milestone {milestone}" in last_run["message"]
    assert last_run["log_file"]
    log_text = open(last_run["log_file"], encoding="utf-8").read()
    assert "not built yet" in log_text


def test_force_flags_parse():
    parser = cli.build_parser()
    assert parser.parse_args(["update", "--force-retrain"]).force_retrain is True
    assert parser.parse_args(["update"]).force_retrain is False
    assert parser.parse_args(["retrain", "--force"]).force is True


def test_bad_date_is_rejected():
    with pytest.raises(SystemExit) as exc:
        cli.main(["predict", "--date", "05/12/2026"])
    assert exc.value.code == 2


def test_backtest_needs_start_and_end():
    with pytest.raises(SystemExit) as exc:
        cli.main(["backtest", "--start", "2000-01-01"])
    assert exc.value.code == 2


def test_missing_config_fails_with_clear_message(tmp_path, tmp_logs, capsys):
    code = cli.main(["--config", str(tmp_path / "nope.yaml"), "status"])
    assert code == cli.EXIT_FAILED
    assert "config file not found" in capsys.readouterr().err
    last_run = read_last_run(tmp_logs)
    assert last_run["status"] == "failed"
    assert "config file not found" in last_run["message"]


def test_unexpected_errors_are_logged_and_not_swallowed(monkeypatch, tmp_logs):
    def boom(args):
        raise RuntimeError("something broke")

    monkeypatch.setattr(cli, "run_command", boom)
    code = cli.main(["status"])
    assert code == cli.EXIT_FAILED
    last_run = read_last_run(tmp_logs)
    assert last_run["message"] == "RuntimeError: something broke"
    log_text = open(last_run["log_file"], encoding="utf-8").read()
    assert "Traceback" in log_text


def test_success_records_ok(monkeypatch, tmp_logs):
    monkeypatch.setattr(cli, "run_command", lambda args: None)
    assert cli.main(["status"]) == cli.EXIT_OK
    assert read_last_run(tmp_logs)["status"] == "ok"
