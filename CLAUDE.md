# MLB plate-appearance model (v2)

Read SPEC.md before starting any task. Work on one milestone at a time.
The end goal is the daily prop report in SPEC.md, "Final product".

## About v1 (../v1/, a sibling folder outside this repo, read-only)
v1 was an earlier prop predictor that kept breaking. Use it for ideas only;
do not import or copy its code.
- Reuse the ideas: DuckDB database, park dimensions, game weather,
  lineups from the MLB Stats API, conditional-probability questions.
- Do not repeat: sportsbook scrapers, vendored and auto-updated libraries,
  split tables built from all games (they leak future data), one model per
  prop threshold, and `|| true` hiding failures.

## Rules
- Every feature uses only data from before the game date. Add a leakage
  test for every new feature.
- Data comes only from the MLB Stats API, Statcast (pybaseball),
  Open-Meteo and Baseball Savant leaderboards. No sportsbook scraping.
- Dependencies are pinned in requirements.txt. Never vendor libraries.
- Failures stop the run with a clear error. Never swallow exceptions.
- Never commit data/, the DuckDB file or raw Statcast files.
- Never modify, move or delete anything in ../v1/.
- Run `python -m pytest` before saying a task is done.
- Ask before starting long jobs such as the full backfill.
- Never hard-code a year, team, park or player. Key everything by MLB IDs
  (player_id, team_id, venue_id, game_pk); seasons come from today's date.
- Unseen things (rookies, new parks, new codes) get a default and a logged
  warning, never a crash; stop only past the thresholds in SPEC.md.
- `update` must run every due job itself. Normal use never requires the
  user to run any other command.
- Keep PROGRESS.md current: at the end of every milestone, record what was
  built, decisions made (and why), anything that differs from SPEC.md,
  known issues, and the next step. Read it at the start of each milestone.
- Commits and pull requests must never include Co-Authored-By lines,
  'Generated with Claude Code', or any other AI attribution. The author is
  Dominick DeVarti only.
