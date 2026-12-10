# Progress

Milestone log for v2. Read this at the start of every milestone (see CLAUDE.md).
SPEC.md is the source of truth; design decisions are made there too.

## Status

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Repo and environment | Done (2026-12-10): tests workflow green on GitHub |
| 2 | Ingestion | Next |
| 3–14 | | Not started |

## Milestone 1: Repo and environment (2026-12-10)

### Built
- `v2/` is its own git repo with `origin` = https://github.com/devartid/mlb-pa-model,
  built on top of the repo's existing "Initial commit" (README), so the first
  push is a fast-forward.
- Package skeleton `mlbmodel/`:
  - `__main__.py`: every command from SPEC.md (`update`, `ingest`, `features`,
    `retrain`, `predict`, `backtest`, `status`, `preseason`, `doctor`).
    Commands not built yet exit with code 2 and name the milestone that builds
    them. `update --force-retrain` and `retrain --force` both parse.
  - `config.py`: loads and validates `config.yaml`. A missing or wrongly typed
    setting stops the run with an error naming it. `season_window()` works
    out the seasons from today's date and the regular-season dates.
  - `logs.py`: console plus `logs/mlbmodel_YYYYMMDD.log`, and
    `logs/last_run.json` (status, log path, report path) for the launchers.
- `config.yaml` with the spec's defaults.
- `requirements.txt`: direct dependencies pinned with `==`.
- `update.command` / `update.bat`: thin launchers (see SPEC.md).
- `.gitignore`, `.gitattributes`, `pyproject.toml` (pytest settings only),
  `.github/workflows/tests.yml` (ubuntu, Python 3.12, pip cache, `pip check`, pytest).
- Tests: CLI behaviour, config validation, season window, launcher line endings
  and exec bit, ignore rules, no hard-coded years in `mlbmodel/`, exact pins.

### Decisions (and why)
- **8 outcome classes:** walk and hit-by-pitch are split, because walk props
  count walks only (HBP is roughly a tenth of the combined class).
- **No MLB-StatsAPI package:** the Stats API is called with `requests` and
  explicit schema checks. One dependency fewer, and every field we rely on is
  checked.
- **Seasons:** `completed_seasons: 6`, counted back from today's date. In
  December 2026 that is 2021–2026, matching the spec's first load. Replaces
  the spec's contradictory "five completed plus current".
- **Pitcher outs:** strikeouts plus outs in play, plus an empirical double-play
  rate per out in play. Base-running outs are not modelled. This approximation
  is documented in SPEC.md.
- **Suspended games:** each PA uses the date it was actually played.
- **Season detection:** Stats API seasons endpoint, to be verified in milestone 2.
- **Reports not committed:** `reports/` is gitignored; one example comes later.
- **Fence distances:** use every distance the venues endpoint gives; try
  `hydrate=weather,officials` on the schedule call (verify in milestone 2).
- **Logs folder is fixed** at `logs/` (not a config setting), so the launchers
  always find `logs/last_run.json` without duplicating date or config logic.
- **Pins are direct dependencies only.** A full transitive freeze breaks
  across macOS, Linux and Windows wheels. The versions are the latest releases
  that resolved together on Python 3.12.16 with `pip check` clean.
- **Thresholds** (gate calibration tolerance, PA ranges, drift, coverage,
  unknown rates, calibration listing rule) are proposed in `config.yaml` as
  each milestone arrives.
- Two commits for the start of history: spec and rules, then milestone 1.
- **No AI attribution in commits or PRs:** the author is Dominick DeVarti
  only, so GitHub's contributors list shows only him. Rule added to
  CLAUDE.md; Claude Code's attribution is turned off in the committed
  `.claude/settings.json` (`attribution.commit` and `attribution.pr` set to
  `""`, `attribution.sessionUrl` false). Both early commits were rewritten
  before the first push to remove their Co-Authored-By trailers.

### Checks run
- GitHub Actions `tests` run 48663511194 on commit b106886: `pip check`
  clean, 73 passed (ubuntu, Python 3.12).
- Fresh local clone: `update.command` built `.venv` from the pins and
  showed the expected milestone-11 message; 73 passed; a failed install
  removes `.venv`.
- One-day pybaseball check (2026-05-12, a past regular-season date):
  `pybaseball.statcast()` 2.2.7 works with pandas 3.1.2 on Python 3.12.
  It returned 15 games, 4,485 pitches, 1,128 plate appearances and 119 columns,
  including `game_pk`, `batter`, `pitcher`, `events`, `stand`, `p_throws`,
  `launch_speed`, `launch_angle`, `estimated_woba_using_speedangle`,
  `pitch_type`, `at_bat_number`, `hc_x`/`hc_y` and `bat_speed`. Columns use
  pandas nullable dtypes (`Int64`, `Float64`) and `game_date` is a string.
  The 19 event values seen that day are all in SPEC.md's mapping table.
- LightGBM trains; it links `libomp` via `@rpath`, provided here by Homebrew
  (`libomp` 22.1.1). PyMC/PyTensor found `clang++` (Xcode CLT installed).

### Differences from SPEC.md
- None outstanding; SPEC.md was updated with every decision above.
- `pyproject.toml`, `mlbmodel/config.py`, `mlbmodel/logs.py` and `logs/`
  were added to the repo structure in SPEC.md.

### Known issues
- `update.bat` has not been run on Windows (no Windows machine here). Its
  line endings are tested; its behaviour needs a manual check on Windows.
- A fresh Mac without Homebrew's `libomp` will fail to import LightGBM.
  `doctor` (milestone 11) and the README must say `brew install libomp`.
- pybaseball 2.2.7 is old and depends on Baseball Savant's page formats. It
  works today; schema checks in milestone 2 are the safety net.
- The "press any key" prompt in `update.command` only appears in a real
  Terminal window; Dominick is checking it with a Finder double-click.

### Housekeeping
- v1 repo devartid/mlb-prop-predictor archived on GitHub (read-only; its
  scheduled workflow no longer runs). Local v1 git history backed up to
  `../v1-local-git-backup` with the old token removed from its config.

### Next step
Milestone 2: ingestion. First verify the live Stats API responses (schedule
with `hydrate=weather,officials`, seasons endpoint, game feed), then write the
schema checks and tests (cursor, pending games, idempotent upserts) before the
ingest code. Ask before starting the full backfill.
