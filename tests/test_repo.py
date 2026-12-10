"""Repo rules: launcher line endings and permissions, no hard-coded years,
nothing that must stay out of git is committable."""

import os
import re
import shutil
import subprocess
import sys

import pytest

from mlbmodel import REPO_ROOT

COMMAND = REPO_ROOT / "update.command"
BAT = REPO_ROOT / "update.bat"


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )


def in_git_repo():
    return shutil.which("git") is not None and git("rev-parse", "--git-dir").returncode == 0


def test_update_command_uses_unix_line_endings():
    data = COMMAND.read_bytes()
    assert data.startswith(b"#!/bin/bash\n")
    assert b"\r" not in data


@pytest.mark.skipif(sys.platform == "win32", reason="no exec bit on Windows")
def test_update_command_is_executable():
    assert os.access(COMMAND, os.X_OK)


def test_update_command_is_committed_executable():
    if not in_git_repo():
        pytest.skip("not in a git repository")
    entry = git("ls-files", "-s", "update.command").stdout
    if not entry:
        pytest.skip("update.command not committed yet")
    assert entry.split()[0] == "100755"


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")
def test_update_command_is_valid_bash():
    result = subprocess.run(["bash", "-n", str(COMMAND)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_update_bat_uses_windows_line_endings():
    data = BAT.read_bytes()
    assert data.count(b"\n") > 0
    assert data.count(b"\n") == data.count(b"\r\n")


def test_gitattributes_sets_launcher_line_endings():
    if not in_git_repo():
        pytest.skip("not in a git repository")
    assert git("check-attr", "eol", "update.command").stdout.strip().endswith("eol: lf")
    assert git("check-attr", "eol", "update.bat").stdout.strip().endswith("eol: crlf")


@pytest.mark.parametrize(
    "path",
    [
        "data/mlb.duckdb",
        "data/raw/statcast_month.parquet",
        "somewhere/else.duckdb",
        "reports/report.csv",
        "logs/last_run.json",
        ".venv/bin/python",
        ".env",
    ],
)
def test_data_and_secrets_are_ignored(path):
    if not in_git_repo():
        pytest.skip("not in a git repository")
    assert git("check-ignore", "--no-index", "-q", path).returncode == 0, path


def test_registry_json_is_not_ignored():
    if not in_git_repo():
        pytest.skip("not in a git repository")
    assert git("check-ignore", "--no-index", "-q", "models/live.json").returncode == 1


YEAR = re.compile(r"(?<![\d.])(19|20)\d{2}(?![\d.])")


def test_no_hard_coded_years_in_package():
    offenders = []
    for path in sorted((REPO_ROOT / "mlbmodel").rglob("*.py")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if YEAR.search(line):
                offenders.append(f"{path.relative_to(REPO_ROOT)}:{number}: {line.strip()}")
    assert not offenders, "hard-coded years found:\n" + "\n".join(offenders)


def test_no_vendored_libraries():
    for name in ("vendors", "vendor", "third_party"):
        assert not (REPO_ROOT / name).exists()


def test_requirements_are_pinned_exactly():
    lines = [
        line.strip()
        for line in (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert lines
    for line in lines:
        assert re.fullmatch(r"[A-Za-z0-9_.\-]+==[A-Za-z0-9_.\-]+", line), line
    names = {line.split("==")[0].lower() for line in lines}
    assert "mlb-statsapi" not in names  # direct requests calls instead (SPEC.md)
