# Project Spec: MLB Prop Model v2

Dec 10, 2026 · Dominick DeVarti

## Overview

v2 is a plate-appearance model of MLB hitters and pitchers that runs through the regular season: one `update` command adds every game completed since the last run, refreshes the features, retrains when due, and scores today's slate. It replaces v1's 30-plus separate prop models and eight scrapers with one model and a small set of official or free, stable data sources.

**Goals**

1. **Predict:** for every hitter in today's lineups, the probability of each plate-appearance outcome, and from those, consistent probabilities for every common prop (hits, total bases, home runs, walks, pitcher strikeouts and outs).
2. **Stay current:** the database updates after every completed game, and the model retrains itself on a schedule, going live only if it beats the current model.
3. **Be trustworthy:** no feature can use information from on or after game day, enforced by tests.
4. **Answer a research question:** is there a hot hand in MLB hitting once talent and matchup are accounted for?
5. **Compare with the market** when real historical lines are available.

**What changes from v1**

| v1 | v2 |
| --- | --- |
| Eight scrapers, including sportsbook pages through a headless browser | Stable sources only: MLB Stats API, Statcast, Open-Meteo weather and Baseball Savant leaderboards; odds from one paid API or not at all |
| Vendored pybaseball and statsapi, git-pulled on every run | Normal pinned installs in `requirements.txt` |
| Game-level box scores | One row per plate appearance |
| One classifier per prop threshold (30-plus models) | One plate-appearance outcome model; every prop is derived from it |
| Split tables built from all games, including future ones | Every feature computed as of the day before the game |
| Self-hosted runner on your Mac; failures hidden with `\|\| true` | Runs anywhere (laptop or GitHub's cloud runners); failures stop the run and are logged |
| GUI, packaging and bet tracker built before the model was proven | No graphical interface in v2: output is the daily report files, run from a command or a double-click launcher; an interface can be added later |

Keep from v1: the DuckDB database idea, park dimensions, weather, lineup ingestion, and the conditional-probability questions. They return in cleaner form.

## Final product

The final product is a daily prop report: after `update` runs, every player in today's lineups has a probability for every supported prop, a fair price, and a minimum price at which the prop is worth betting. The repo, README and report around it are the portfolio piece; the daily report is what you use during the season.

**Props covered**, all derived from the one plate-appearance model and the game simulation:

| Player | Props | Status |
| --- | --- | --- |
| Hitters | Hits 1+, 2+, 3+; singles 1+, 2+; doubles 1+; triples 1+; home runs 1+, 2+; total bases 2+, 3+, 4+ (lines 1.5, 2.5, 3.5); walks 1+; strikeouts 1+, 2+ | Core |
| Pitchers | Strikeouts at any line (for example 3.5 to 8.5); outs recorded; hits allowed; walks allowed | Core |
| Hitters | Runs, RBIs, hits + runs + RBIs | Stretch: needs a base-state simulation of the whole lineup, since runs and RBIs depend on teammates |
| Pitchers | Earned runs | Stretch: same base-state simulation |
| Hitters | Stolen bases | Stretch: needs a separate model of steal attempts and success |

Because every prop comes from the same simulation, the numbers are always consistent, and any new line (for example 6.5 strikeouts instead of 5.5) works without a new model.

**Strikeout props and matchups.** A pitcher's strikeout probabilities come from simulating him against each actual hitter in tonight's lineup, in batting order, until his expected exit. Each plate appearance uses that hitter's strikeout rate, chase and contact rates, platoon split and pitch-type matchup against this pitcher's arsenal, plus the umpire's strike zone and the catcher's framing. A lineup full of high-contact hitters lowers his strikeout odds; a lineup that chases sliders raises them for a slider-heavy pitcher.

**Fair odds and the minimum odds to bet.** For each prop with model probability *p*:

- Fair decimal odds are 1 / *p*; converted to American odds, a 40% prop is fair at +150 and a 60% prop is fair at −150.
- The **minimum odds to bet** add a required edge, set in a config file (default 5%): minimum decimal odds = (1 + edge) / *p*. For the 40% prop, that is 2.625, or +163: bet it only at +163 or better.
- Props are listed only where the backtest showed the model is well calibrated in that probability range, so a long-shot home run price is not trusted beyond what the data supports.

**Report format** (`reports/YYYY-MM-DD.csv` plus a readable HTML version), one row per player and prop. Reports are kept locally and not committed (`reports/` is gitignored); one example report is committed later for the README.

| Column | Meaning |
| --- | --- |
| Player, team, opponent, opposing pitcher or lineup | Who and against whom |
| Prop and line | For example, total bases over 1.5 |
| Model probability | From the simulation |
| Fair odds | American and decimal |
| Minimum odds to bet | Fair odds plus the required edge |
| Key drivers | The top three SHAP factors in plain words, for example "wind blowing out 12 mph," "faces a slider-heavy pitcher" |
| Current best price and edge | Only if an odds API is connected; otherwise blank |

Sort the report by edge when prices are available, or by probability when they are not. With prices connected, a short "best bets" list shows only props currently priced at or above their minimum odds.

**Tracking results.** Store every report and, once games finish, the outcomes. Track calibration of the live predictions and, with odds connected, return on investment and closing line value (whether your price beat the final market price). Closing line value is the best early sign of a real edge, long before win-loss records mean anything.

**Using it responsibly.** The model has no proven edge until a full season of real closing lines says so. Use flat, small stakes; any stake-sizing rule (such as a fraction of the Kelly criterion) stays optional and capped. For the Tigers and other teams, present the project as player forecasting; the betting layer is one application of it.

## The update cycle

Every run of `update` does the same five steps, whether it runs after one game, nightly, or the next morning.

```
update command (or double-click update.command / update.bat) -- the only command needed
  0. Health check    data sources reachable, database readable, live model loads
                     (first update of a new season then runs `preseason`)
  1. Sync games      new Final games since the cursor, 3-day look-back
  2. Check data      gaps, PA counts, schema checks; stop the run if anything is wrong
  3. Features        rebuilt as of yesterday (talent, matchup, environment, ...)
  4. Refit + gate    talent model if a month has passed; LightGBM re-tune if a week
                     has passed, otherwise a daily refit; promote only if it beats
                     the live model on the last 14 days
  5. Predict         today's slate: daily prop report with fair and minimum odds
  On failure: the full `doctor` check runs and prints what to fix next to the error.
```

A failed data check stops the run before anything is retrained or predicted. The model refits every day on all games through yesterday, and every refit goes through the gate; deeper re-tuning runs weekly and the talent model refits monthly.

## Data sources and ingestion

Two sources carry the model, and the database can update after every completed game: the MLB Stats API marks a game Final with its box score right after it ends, and Statcast pitch data usually appears on Baseball Savant within a few hours, sometimes the next morning.

| Source | Access | What it provides | When it is ready |
| --- | --- | --- | --- |
| MLB Stats API | Direct JSON calls with `requests`, each response checked against an explicit schema (no client package) | Schedule, game status, lineups, probable pitchers, box scores, game-time weather (temperature, wind) | Final status and box score right after the game |
| Statcast (Baseball Savant) | `pybaseball.statcast(start, end)` | Every pitch: result, exit velocity, launch angle, estimated wOBA, pitch type, batter and pitcher hand | Usually within hours of the game |
| Park dimensions and factors | Static table, refreshed each season | Fence distances and heights, park factors computed from your own data | Once per season |
| Odds (optional) | One paid API, such as The Odds API | Prop lines and prices | Snapshotted daily going forward |

**Extra sources for the full feature catalog**

| Source | Access | What it adds |
| --- | --- | --- |
| Open-Meteo historical weather API | Free JSON API by latitude, longitude and hour | Hourly temperature, humidity, dew point, air pressure, wind speed and direction, precipitation at each stadium at first pitch, for every past game; forecasts for today's games |
| Stadium table (built once by you) | MLB Stats API venues endpoint, saved as a CSV and reviewed each season | Latitude, longitude, elevation, roof type (open, retractable, fixed dome), compass bearing from home plate to center field, fence distance and height by direction, playing surface |
| Baseball Savant leaderboards | `pybaseball` functions or CSV downloads | Outs above average (team defense), catcher framing, bat tracking (bat speed, 2024 onward) |
| MLB Stats API game feed | Already in use | Home plate umpire, venue, roof and weather condition text, attendance, start time |

Statcast pitch rows already carry most hitting and pitching detail: pitch velocity, spin rate and movement, release extension, batted-ball exit velocity, launch angle, and hit coordinates (spray direction).

Injury history comes from the same MLB Stats API, through its transactions endpoint: every injured list placement, rehab assignment and activation since 2021 (see Feature catalog: injuries).

Install `pybaseball` normally with a pinned version, and call the Stats API directly with `requests`. Do not vendor or auto-update anything. No sportsbook scraping: it breaks without warning and usually violates the books' terms of service.

**How one sync works** (`mlbmodel/ingest.py`)

1. Read the sync cursor: the latest game date fully loaded.
2. Ask the Stats API for every game from three days before the cursor through today.
3. Keep games with status Final. Skip postponed or suspended games, and handle doubleheaders by `game_pk`, never by date.
4. Pull Statcast for those dates. A Final game with no Statcast rows yet is marked pending and retried on the next run.
5. Upsert: delete and reinsert rows for each `game_pk` inside one transaction, so reruns never create duplicates and a crash never leaves half a game.
6. Advance the cursor only past games that loaded completely.
7. Write a log line: games added, games pending, rows written, run time.

The three-day look-back catches late Statcast corrections and suspended games that finish later. Any failed step stops the run with a clear error; nothing is silently skipped.

**First load (backfill).** Pull the last six completed regular seasons (`seasons.completed_seasons: 6` in `config.yaml`, counted back from today's date; run in December 2026, that is 2021 through 2026) in weekly chunks with a pause between requests, cached as Parquet, then load into DuckDB. Statcast queries are limited in size, so weekly chunks are the safe unit. Expect several hours once; after that each update takes minutes.

**Database tables** (`data/mlb.duckdb`)

| Table | Grain | Contents |
| --- | --- | --- |
| `games` | One row per game | `game_pk`, date, teams, park, status, start time, temperature, wind speed and direction, roof status |
| `pitches` | One row per pitch | Raw Statcast columns, kept for later feature work |
| `plate_appearances` | One row per PA | Batter, pitcher, hands, inning, base-out state, lineup slot, outcome class, exit velocity, launch angle, estimated wOBA |
| `lineups` | One row per player per game | Batting order and position, from the Stats API |
| `players` | One row per player | Name, bats, throws, birth date |
| `parks` | One row per park and season | Dimensions and computed park factors |
| `odds` (optional) | One row per prop line | Player, market, line, price, book, timestamp |
| `sync_log` | One row per run | Cursor, games added, pending games, errors |

**Tables added by the feature catalog:** `stadiums` (one row per park and season: coordinates, elevation, roof type, center-field bearing, fence distances and heights; built from `reference/stadiums.csv`), `weather` (one row per game: hourly conditions at first pitch from Open-Meteo, computed air density and wind components), `injuries` (one row per injured list stint), `umpires` (home plate umpire per game), and `leaderboards` (team defense, catcher framing, sprint speed and bat tracking by season).

**Outcome classes for each PA (eight):** strikeout, walk, hit-by-pitch, out in play, single, double, triple, home run. Walks and hit-by-pitch are separate classes because walk props count walks only. Sacrifice flies count as outs in play; sacrifice bunts and catcher's interference are excluded. The mapping lives in one function with a test (see Statcast event mapping).

## Features

Every feature for a plate appearance on date *d* is computed only from games before *d*. This as-of rule is the fix for v1's leak, and a test enforces it.

**How to build them.** In SQL, use window frames that end one row before the current game (`ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING`), or build one daily snapshot of each player's stats as of each date and join on `snapshot_date < game_date`. Same-day games, including the first game of a doubleheader, are never used for the second. For a suspended game resumed on a later date, each plate appearance uses the date it was actually played, not the game's official date.

| Group | Features | Notes |
| --- | --- | --- |
| Batter talent | Shrunk K%, BB%, xwOBA on contact, barrel rate, ground-ball rate, HR per fly ball | Shrinkage toward league average by sample size; the PyMC model in Models replaces the simple version |
| Pitcher talent | Shrunk K%, BB%, xwOBA allowed, barrel rate allowed, pitch mix shares, average fastball velocity | Starters and relievers estimated separately |
| Matchup | Batter hand vs. pitcher hand, shrunk platoon splits for both, times through the order | Raw platoon splits are very noisy; always shrink |
| Environment | Park factor by outcome, temperature, wind speed and direction relative to center field, roof open or closed | Wind direction comes as text from the Stats API; map it to blowing out, in, or across |
| Context | Home or away, lineup slot, rest days, day or night game | Lineup slot drives expected plate appearances |
| Recent form and streaks | Rolling xwOBA over the last 7, 15 and 30 days; hitless in last 2, 3 and 4 PAs; hits in last 5 games | Used in the model and tested separately in the hot-hand study |

Start with batter talent, pitcher talent, matchup and environment. Add recent form last, and keep it only if it improves validation log loss.

**Expected plate appearances.** A separate small model predicts each hitter's PA count from lineup slot, home or away, and team run environment. Leadoff hitters average about one more PA per game than ninth hitters, and the props depend on it.

### Feature catalog: weather, roofs and park geometry

Every game gets its own weather and park conditions at first pitch, with roofs handled explicitly so indoor games never carry outdoor weather.

**Weather at first pitch** (source priority in the table below)

- Temperature, humidity, dew point, air pressure, precipitation, cloud cover.
- **Air density**, computed from temperature, pressure, humidity and elevation. Thinner air means less drag and longer fly balls; it folds the separate weather effects into one physically meaningful number.
- **Wind as a vector relative to the field.** Convert the wind's compass direction and speed into two components using the stadium's home-to-center bearing: blowing out to center (positive helps fly balls) and blowing across from left to right (pushes balls toward one foul line).
- Pull-side wind: the wind component along each batter's pull direction, so a right-handed pull hitter benefits from wind blowing out to left.

**Weather source priority**

| Field | Past games | Today's games | Why |
| --- | --- | --- | --- |
| Wind speed and direction | MLB Stats API ballpark reading (for example "12 mph, Out To CF"); Open-Meteo only if missing or "Varies" | Open-Meteo forecast at first-pitch hour, converted to field-relative components | The ballpark reading is taken at the park and is already relative to the field; grid models miss how stands block and swirl wind |
| Temperature | Stats API reading; Open-Meteo if missing | Open-Meteo forecast | Both are close; the ballpark reading is measured on site |
| Humidity, dew point, air pressure | Open-Meteo historical | Open-Meteo forecast | The Stats API does not record them; needed for air density |
| Precipitation, cloud cover | Open-Meteo historical | Open-Meteo forecast | Context for rain-shortened or delayed games |
| Roof status | Stats API condition text ("Roof Closed", "Dome") | Stats API when posted; otherwise the configurable default rule under Formulas, flagged in the report | Decides whether outdoor weather applies |

Store every field with a `source` column (stats\_api or open\_meteo) so the model and tests can tell them apart. Open-Meteo is free for non-commercial use; selling predictions would require its paid plan.

**Roof logic**

| Roof type | What the model sees |
| --- | --- |
| Open-air park | Actual weather and wind |
| Fixed dome | Indoor flag on; temperature set to a typical indoor value, wind zero, air density from elevation only |
| Retractable roof | Roof status per game from the Stats API condition text (for example, "Roof Closed"); closed games treated like a dome, open games like an open-air park |

Keep an `indoor` flag as its own feature, and test that no indoor game has a non-zero wind value.

**Park geometry**

- Every fence distance the venues endpoint provides (left line through right line), plus fence heights where added by hand, from the stadium table.
- Elevation, playing surface (grass or turf), and foul territory size.
- **Park factors by outcome and batter hand**, computed from your own data with shrinkage: singles, doubles, triples, home runs, strikeouts and walks each get their own factor, because a park can boost doubles while suppressing home runs.
- **Park-adjusted home run probability for each batted ball type** (described under Hitting): combines where a hitter tends to hit the ball with how far the fence is in that direction.

**Daylight and timing:** day or night start, and sun angle at first pitch for day games, the cleaner version of v1's glare idea.

### Feature catalog: pitching

Pitching features describe who is on the mound for each plate appearance, how good his stuff is, how tired he is, and who comes in after him.

| Group | Features |
| --- | --- |
| Handedness and platoon | Throwing hand; shrunk splits vs. left- and right-handed batters for strikeouts, walks, xwOBA allowed and home runs |
| Results-based talent | Shrunk K%, BB%, xwOBA allowed, barrel rate allowed, ground-ball rate, home runs per fly ball |
| Arsenal (stuff) | Pitch mix shares; average velocity, spin rate, horizontal and vertical movement, and release extension for each pitch type; velocity relative to his own season average (a drop can signal fatigue or injury) |
| Command and approach | Zone rate, first-pitch strike rate, chase rate induced, whiff rate by pitch type |
| Workload and fatigue | Pitch count so far in the game, times through the order, days of rest, pitches in his last start, innings over the last 30 days |
| Expected exit | A small model predicting how many batters the starter faces, from pitch count limits, recent outings and his efficiency |
| Bullpen | For PAs after the starter's expected exit: the team's bullpen quality, which relievers pitched the previous two days (fatigue), and the likely closer and setup arms |
| Weather interactions | Temperature and air density interacted with pitch type and spin, since breaking balls move differently in thin or cold air; the model learns these interactions instead of noisy per-pitcher weather splits |

Pitcher-specific weather splits (for example, one pitcher's ERA in cold games) are too small to trust on their own. Give the model the weather and the pitcher's arsenal and let it learn how they combine, then check with SHAP whether those interactions actually matter.

**Pitcher props** (strikeouts, outs recorded, hits and walks allowed) come from simulating his expected batters faced against the actual opposing lineup, using all of the above.

### Feature catalog: hitting

Hitting features describe how a batter makes contact, where he hits the ball, and how his strengths line up with today's pitcher and park.

| Group | Features |
| --- | --- |
| Plate discipline | Shrunk K%, BB%, chase rate, whiff rate, zone contact rate |
| Contact quality | Average exit velocity, hard-hit rate (95+ mph), barrel rate, sweet-spot rate (8° to 32° launch angle), xwOBA on contact |
| Batted-ball shape | Ground-ball, line-drive and fly-ball rates; average launch angle |
| Spray direction | Pull, center and opposite-field rates overall and on fly balls, from Statcast hit coordinates |
| Bat tracking (2024 onward) | Average bat speed and squared-up rate, where available |
| Platoon | Shrunk splits vs. left- and right-handed pitchers |
| Speed | Sprint speed (from Savant), which drives infield hits, doubles and triples |
| Age | Age on game day, for aging-curve effects |

**Park-adjusted home run model.** This is the heart of the ballpark idea, done properly:

1. From every past batted ball, learn how far it would carry from exit velocity, launch angle, spray direction and air density, and whether it would clear the fence in each direction of each park.
2. For each hitter, take his recent fly-ball profile: how hard he hits them, at what angles, and which direction.
3. Replay that profile in today's park with today's air density and wind to get his expected home runs per fly ball here. A pull-heavy right-handed hitter gains in a park with a short left-field fence; the same hitter in a deep park loses.

That expected value becomes one feature for the main model, and it is easy to explain to a coach or scout.

**Pitch-type matchups.** For each batter, his shrunk results (whiff rate, xwOBA) against each pitch type: four-seam fastball, sinker, slider, curveball, changeup and so on. Weight those by today's starter's pitch mix to get a matchup score. A hitter who struggles against sliders facing a pitcher who throws 40% sliders shows up in the numbers, not just in handedness.

### Feature catalog: defense, umpires, schedule and travel

These are the less obvious factors that still move specific props.

| Group | Features | Props it moves most |
| --- | --- | --- |
| Team defense | Opponent's outs above average, overall and by infield and outfield | Hits, singles, doubles |
| Catcher | Opposing catcher's framing runs (extra called strikes) | Strikeouts and walks |
| Home plate umpire | Umpire's historical called-strike rate on borderline pitches and strikeouts per game, shrunk | Strikeouts and walks |
| Lineup context | Batting order slot, quality of hitters around him, team's recent runs per game | Plate appearances, runs, RBIs |
| Schedule and travel | Days since last game, games in the last 7 days, time zones crossed in the last 2 days, day game after a night game | Small fatigue effects on every outcome |
| Rest and health | Days since last appearance, returning from the injured list, recent days off | Plate appearances and performance |
| Season timing | Month of season, and early-season flag when samples are small | Weights how much shrinkage matters |

Umpire assignments are announced on game day, so the `update` command must fetch them before predicting; if unknown, use the league average.

### Feature catalog: injuries

Injury history can be measured from public transaction records, and severity can be estimated from the type of injured list stint, the body part, and how long the player was actually out.

**Source: MLB Stats API transactions** (`/api/v1/transactions` with a date range). Every injured list placement, transfer to the 60-day list, rehab assignment and activation is recorded with a date and a description, for example "placed on the 10-day injured list. Left hamstring strain." v1 only pulled today's status; v2 backfills the full history from 2021 so the model can learn from past returns. Store it in an `injuries` table with one row per stint: player, start date, end date, list type, body part, injury type and the raw description.

**Measuring severity**

| Signal | How it is built | Why it indicates severity |
| --- | --- | --- |
| List type | 10-day (position players), 15-day (pitchers), 60-day, or transferred to the 60-day list | Teams use the 60-day list for injuries they expect to be long |
| Days missed | End date minus start date for completed stints | The most direct measure, known once the player returns |
| Body region and injury type | Parsed from the description text into categories: hamstring, oblique and core, back, shoulder, elbow (including UCL), wrist and hand, knee and ankle, head (concussion), illness | Different injuries affect different skills; a wrist injury can sap power, a shoulder or elbow injury can cut a pitcher's velocity |
| Surgery | Keywords such as "surgery" or "Tommy John" in the description | Surgeries mean long recoveries and bigger performance changes |
| Rehab games | Number of minor-league rehab games before activation | Longer rehab often means a slower return |
| Recurrence | Same body region injured again within 12 months | Signals a lingering problem |

Start parsing descriptions with a keyword map and a test for each category. As an extension, an NLP classifier can handle unusual wording, which ties back to your Applied NLP coursework. Some descriptions are vague ("undisclosed injury"); give those their own category rather than guessing.

**Features for the model**

- **Injury proneness:** number of injured list stints and total days missed over the last one and three seasons, shrunk toward the league average for his age and position.
- **Return phase:** games and plate appearances since activation, plus a flag for the first 10 games back. Let the effect fade over time instead of switching off at a fixed date.
- **Severity of the most recent stint:** days missed, list type, body region and surgery flag.
- **Physical signals after a return:** for hitters, exit velocity and bat speed in recent games compared with their pre-injury baseline; for pitchers, fastball velocity and spin compared with before the injury. These measure how the player looks now, not just what the injury was.
- **Workload limits:** starters coming back usually face pitch-count limits, so feed recent pitch counts into the expected-exit model.
- **Day-to-day absences:** games missed in the last 7 days while his team played, with no injured list stint. This catches minor injuries the transaction records miss.

**A small research question to report:** how much does performance dip after a return, and for how long, by injury region? Compare each returning player's outcomes with the model's expectation from his pre-injury talent. Keep the categories broad, since some injury types have only a handful of cases per season, and shrink the estimates.

As with everything else, every injury feature uses only information public before the game, and gets its own leakage test.

### Keeping a big feature set honest

A deep feature set is a strength only if every group proves it helps; v1's many raw splits were part of why it looked good in testing and failed live.

1. **Add groups in order, and measure each one.** Talent, then matchup, then park and weather, then pitching detail, then hitting detail, then defense and umpires, then injury history, then recent form. Each group stays only if walk-forward log loss improves; the ablation table records it.
2. **Shrink every split.** Any rate cut by hand, pitch type, park or weather is noisy; always shrink it toward its group average by sample size.
3. **Prefer physics over splits.** Air density and the park-adjusted home run model beat "this hitter's stats in hot games," which is mostly noise.
4. **Check what the model uses.** SHAP after every major addition, and drop features with no real effect.
5. **Watch for drift.** Rule changes, such as the 2023 shift ban and pitch clock and any changes to the baseball itself, can make older seasons less representative. Add a season indicator and compare performance when training on recent seasons only.
6. **Everything as of the day before.** Every new feature gets a leakage test before it enters the model.

## Models

One model predicts the outcome of each plate appearance; every game prop is then derived from it, so the probabilities always agree with each other.

| Stage | Model | Purpose |
| --- | --- | --- |
| 1. Baseline | League-average outcome rates, then each player's shrunk season rates | The numbers every later model must beat |
| 2. Main model | LightGBM multiclass over the eight outcome classes | Learns non-linear effects and interactions, such as a fly-ball hitter in a warm, small park |
| 3. Talent model | Hierarchical Bayesian model in PyMC | Estimates each player's true rates with honest shrinkage; its estimates become features for stage 2 |
| 4. Game simulation | Monte Carlo over expected plate appearances | Turns PA probabilities into prop probabilities |

**Stage 2: LightGBM.** Objective multiclass, tuned with walk-forward validation by date (never random folds), early stopping, and the same settings search approach as the xG project. Calibrate the class probabilities on a held-out month if the calibration curves show drift.

**Stage 3: the hierarchical talent model.** For each outcome rate, every player's rate is drawn from a league-wide distribution, so a hitter with 60 PAs is pulled strongly toward average and one with 600 barely moves. Start with one rate (strikeout rate is the cleanest: it stabilizes quickly), then extend to walks, home runs and xwOBA on contact. Fit it once before the season and refit monthly; check r-hat, effective sample size and a posterior predictive check, as in the xG project.

**Stage 4: from plate appearances to props.** For each hitter in today's lineup:

1. Predict outcome probabilities for each expected PA, adjusting later PAs for times through the order and the likely move to the bullpen.
2. Simulate the game 10,000 times: draw the number of PAs, then an outcome for each.
3. Read prop probabilities straight from the simulations: P(1+ hit), P(2+ total bases), P(1+ HR), and so on. Any new line works without a new model.

Pitcher props work the same way from the batter side: simulate the opposing lineup against the starter until his expected exit, and count strikeouts and outs.

**Outs recorded is an approximation.** Each strikeout and each out in play counts one out; each out in play adds a second out with an empirical double-play probability (double plays per out in play, estimated from the data as of the day before). Base-running outs (caught stealing, pickoffs) are not modelled, so outs recorded is slightly understated; the base-state simulation (stretch) would replace this rule. The report and README state the approximation. A quick check: P(at least one hit) in closed form is one minus the product of each PA's probability of no hit, and the simulation should match it.

**Comparing with the market** (optional). Convert book prices to implied probabilities, remove the bookmaker's margin, and compare. Report calibration and log loss for both; only report betting returns over a full season of real closing lines.

## Retraining and the evaluation gate

The model updates itself from new games, but a retrained model goes live only if it beats the current one on recent games it has not seen.

**Commands** (one entry point, `python -m mlbmodel <command>`)

**`update` is the only command needed.** It checks what is due and runs it, in this order: health checks, preseason (if a new season started), ingest, data checks, features, talent-model refit (if a month has passed), LightGBM re-tune (if a week has passed) or daily refit, the gate, and the report. The other commands below exist for debugging and backtests; no normal use requires them.

| Command | What it does | When |
| --- | --- | --- |
| `update` | Sync completed games, refresh features, retrain if due, score today's slate; `--force-retrain` refits and re-tunes even if not due | After games, nightly, or any time |
| `ingest` | Sync completed games only | Inside `update`, or alone |
| `features` | Rebuild the as-of feature tables | Inside `update` |
| `retrain` | Train a challenger model and run the gate | Daily inside update; full re-tune weekly; forced with `--force` |
| `predict --date YYYY-MM-DD` | Score a slate with the live model | Inside `update`, or for any past date |
| `backtest --start --end` | Walk-forward evaluation over a date range | When changing features or models |
| `status` | Cursor, pending games, live model version, last metrics | Any time |

Two more commands support long-term use: `preseason` (runs automatically on the first update of a new season; see Season-to-season adaptability) and `doctor` (the full health check, which update runs automatically when something fails).

**Double-click launchers** (repo root), so updating never requires typing a command:

| File | System | What it does |
| --- | --- | --- |
| `update.command` | Mac | Opens in Terminal when double-clicked |
| `update.bat` | Windows | Opens in Command Prompt when double-clicked |

Both do the same steps and nothing more:

1. Change to the folder the launcher lives in, so it works from anywhere.
2. Create `.venv` and install `requirements.txt` if the virtual environment does not exist yet; otherwise use it as is (no automatic upgrades).
3. Run `python -m mlbmodel update`, passing along any extra arguments (for example `--force-retrain`).
4. If the run succeeds, open today's HTML report in the default browser. If it fails, show the error and the log file path. Both paths come from `logs/last_run.json`, which `mlbmodel` writes at the end of every run, so the launchers need no date logic.
5. Wait for a key press before closing, so the output stays readable.

The launchers stay thin wrappers: all logic lives in the Python package, so behaviour is identical on both systems and in tests. `update.command` must be executable (commit it with `git update-index --chmod=+x update.command`) and use Unix line endings; `update.bat` uses Windows line endings. A `.gitattributes` file enforces both.

No graphical interface is built in v2; the HTML report is the readable view. An interface can be added after the model is validated.

**The gate**

1. Train the challenger on all data up to 14 days ago.
2. Score the last 14 days with both the challenger and the live model.
3. Promote the challenger only if its log loss is lower and its calibration is no worse; otherwise keep the live model and log why.
4. After a promotion, retrain the winner on all data through yesterday so it uses the newest games.

**Model registry** (`models/`): each trained model is saved with a version number, training date range, feature list, settings and gate metrics in a JSON file. `models/live.json` points to the current model, so rolling back is one line.

**Fresh data every day.** Yesterday's games always shape today's predictions: talent estimates, recent form, injuries and matchups are recalculated in every update, and the model's weights are refit daily on top of that.

**Training cadence**

| What | How often | Why |
| --- | --- | --- |
| Ingest games, refresh all features | Every `update` | Each new game changes talent, form, injury and matchup features |
| Refit LightGBM with its current settings, then gate | Daily, inside `update` | Takes minutes; folds in yesterday's games; the gate blocks a bad refit |
| Re-tune LightGBM settings (search), then gate | Weekly | Settings drift slowly; searching daily would waste time and overfit to noise |
| Refit the PyMC talent model and recompute park factors | Monthly, and in the preseason step | Slow to fit and slow to change |

All cadences live in `config.yaml`, so they can change without code.

Each job is "due" based on when it last succeeded, stored in the model registry, not on the day of the week. If you skip a few days or a week, the next `update` catches up on everything that is overdue. If a job fails, the next run retries it.

**Scheduling options**

- **Manual:** run `update` yourself whenever you want.
- **Scheduled on your laptop:** a cron job or launchd task, if the machine is on.
- **Cloud (recommended for the Tigers story):** a GitHub Actions workflow on GitHub's own runners, every few hours during the season. The DuckDB file lives in cloud storage (Google Cloud Storage), or the tables live in BigQuery; the job downloads, updates and uploads them. This gives you real, listable cloud experience.

Off-season, `update` finds no new Final games and exits cleanly; the first spring run picks up where the cursor left off.

## Season-to-season adaptability

The system is built to start each new season with no code changes: nothing is keyed to a year, a team name or a fixed list of players or parks, and anything new starts from a sensible default that sharpens as games are played.

**Design rules that make this work**

- Every record is keyed by the MLB Stats API's permanent IDs: `player_id`, `team_id`, `venue_id`, `game_pk`. Names are labels only.
- No year, team, park or player is hard-coded anywhere. Seasons come from today's date; regular-season start and end dates come from the Stats API seasons endpoint (verified against a live response in milestone 2).
- Anything unseen (a rookie, a new park, a new umpire, a new pitch type) gets a default prior and is never a crash.
- Unknown codes are logged as warnings and handled with a fallback; the run stops only when unknowns are frequent enough to mean the data changed.

**The preseason step.** The first `update` that finds a new regular season runs `preseason` automatically (it can also be run by hand):

1. Refresh `reference/stadiums.csv` from the venues endpoint for every venue on the new schedule.
2. Refresh players and rosters.
3. Roll the training window forward by one season.
4. Recompute league baselines and park factors, refit the talent model, re-tune LightGBM, and run the gate.
5. Write a preseason summary: new venues, venues whose dimensions changed, new players without history, and any warnings.

**What changes, and how it is handled**

| Change | How the system handles it |
| --- | --- |
| New season starts | Preseason step runs automatically; early-season rates lean on last season through shrinkage, so a hot first week does not dominate |
| Rookies and call-ups with no MLB history | Prior is the league average for his role (hitter, starter, reliever) and age, shrunk heavily; any lineup player not yet in the database is fetched from the people endpoint, never skipped |
| Trades, free agency, mid-season moves | Player features follow the player ID; team context (park, defense, lineup, bullpen) comes from the team he plays for in that game |
| Team relocations, renames, temporary homes, neutral-site games | Each game's park comes from its own `venue_id`, so a team playing in a temporary home (such as the Athletics in Sacramento) or a series abroad is handled game by game |
| A brand-new stadium | Its row is created from the venues endpoint; park factors start from a physics estimate (fence distances, elevation, roof) blended with neutral, then shift toward the observed factors as games are played there |
| Renovations and fence changes | Park factors are stored by venue and season; if dimensions change, that venue's factors restart from the physics estimate |
| Rule and equipment changes (pitch clock, shift limits, ball changes, automated ball-strike challenges) | League baselines are rolling; recent seasons carry more weight in training; season is a feature; the gate and drift monitor catch any drop in accuracy |
| League-wide offense swings | Same rolling baselines and recency weighting |
| New pitch types or names | Pitch codes map to families (four-seam, sinker, cutter, slider and sweeper, curveball, changeup and splitter, knuckleball, other); an unknown code goes to "other" with a warning |
| New Statcast fields, or fields that stop appearing | Optional features; LightGBM accepts missing values; a feature with too little coverage is switched off automatically and reported |
| New injured-list types or new wording | Unparsed descriptions go to an "other" category with a warning |
| New umpires or catchers | Start at league average and shrink toward their own numbers |
| Expansion teams or realignment | Nothing assumes 30 teams or fixed divisions |
| Doubleheaders, suspended and postponed games, international time zones | Handled by `game_pk`, the date each plate appearance was actually played, and UTC start times |
| Spring training, All-Star Game, postseason | Only regular-season games are used for training and predictions; postseason predictions can be switched on in config later |
| Off-season | `update` finds no games, reports "off-season" and exits cleanly |

**Monitoring so problems surface early**

- **Schema checks:** every API response is checked for required fields and types; a missing field stops the run with a message naming it, instead of producing quietly wrong data.
- **Drift monitor:** live log loss and calibration over the last 14 and 30 days are compared with the backtest; if accuracy drops past a threshold in `config.yaml`, the report header shows a warning and the next update forces a full re-tune.
- **`doctor` command:** runs automatically. A quick version starts every update (data sources reachable, database readable, live model loads, enough disk space); if an update fails, the full check runs and prints what to fix next to the error. It can also be run by hand.

**What can still need a human.** No system can promise zero maintenance forever. If MLB or Baseball Savant changes its data format, or pybaseball breaks after a website change, the schema checks will stop the run with a clear message and a small code fix will be needed. Adding new prop types beyond the stretch list also needs new code. Everything else above runs on its own.

## Evaluation and tests

The headline test is a full held-out season: train through 2025, then walk forward through 2026 day by day, refitting daily and re-tuning weekly through the gate, exactly as the live system would.

**Metrics**

- Plate-appearance level: multiclass log loss (primary), Brier score per class, and calibration curves for strikeouts, walks, hits and home runs.
- Prop level: log loss and calibration for P(1+ hit), P(2+ total bases), P(1+ HR) and pitcher strikeout lines.
- Ablation table: baseline, plus talent, plus matchup, plus environment, plus recent form. Each row shows what that layer adds.
- Market comparison, only with real historical lines: your log loss vs. the no-margin implied probabilities.

**Tests** (`pytest`, run in GitHub Actions on every push)

- **No leakage:** for a sample of plate appearances, recompute every feature from data strictly before the game date and assert it matches the stored value.
- **No leakage in splits:** platoon, park, home-away and injury features change only after games are played, never from future games.
- **Doubleheaders:** features for game 2 never include game 1 of the same day.
- **Outcome mapping:** every Statcast event type maps to exactly one of the eight classes or is excluded.
- **Idempotent sync:** running `ingest` twice gives identical row counts.
- **Pending games:** a Final game without Statcast data stays pending and does not advance the cursor.
- **Roofs:** no indoor or roof-closed game has non-zero wind, and air density uses elevation only for them.
- **Weather math:** air density and wind components match hand-computed values for known cases.
- **Injury parsing:** sample transaction descriptions map to the right list type, body region and surgery flag.
- **Probabilities:** each PA's eight class probabilities sum to 1; simulated P(1+ hit) matches the closed-form value within simulation error; P(2+ hits) is never above P(1+ hit).
- **Gate:** a deliberately worse challenger is rejected.

**Data-quality checks** inside every `update`: no missing game dates in the season so far, plate appearances per team-game within a normal range, and no player with impossible stats. A failed check stops the run with a clear message.

## Research piece: the hot hand

This study turns your v1 conditional-probability idea into a question a front office cares about: does recent form predict the next plate appearance once talent and matchup are known? It pairs with the xG finding that finishing above expectation does not repeat.

1. **Raw conditional probabilities.** P(hit) after 0, 1, 2, 3 and 4 straight hitless PAs, and after hot stretches (for example, 8+ hits in the last 5 games). These are the numbers v1 computed.
2. **Controlled comparison.** Compare each PA's actual outcome with the model's expected probability from talent, matchup and environment, without any streak features. If streaks matter, the gap (actual minus expected) should differ by streak state.
3. **Formal test.** Add streak features to the model and check whether walk-forward log loss improves beyond chance, using a bootstrap over games as in the xG project.
4. **Watch for selection bias.** Within a game, a hitless streak often means a tough pitcher, so streak effects can be matchup effects in disguise. Step 2 handles this; say so in the write-up.

Within-game PAs are fine for this study, since it asks about the next PA. For pregame props, only information from before first pitch can be used.

The result is publishable either way: "no hot hand after controls" is as useful to a front office as finding one.

## Implementation reference

This section gives the concrete defaults, mappings and formulas, so the project can be built from this spec alone. Where a source's field names are given, verify them against a live response first and adjust if they differ. Thresholds not given here (gate calibration tolerance, PA ranges, drift, feature coverage, unknown-value rates, the calibration listing rule) are proposed in `config.yaml` when their milestone arrives and recorded in PROGRESS.md.

### Defaults (`config.yaml`)

| Setting | Default |
| --- | --- |
| Seasons to keep | `completed_seasons: 6`: the last six completed regular seasons, plus the current one while it is under way, worked out from today's date (run in December 2026, that is 2021 to 2026); no year is hard-coded |
| Final held-out test | 2026 season, walked forward day by day |
| Retrain cadence | Refit daily in every `update`; re-tune when 7 days have passed since the last one; talent model and park factors monthly and in the preseason step |
| Gate window | Last 14 days of games |
| Simulations per player per game | 10,000 |
| Required edge for minimum odds | 5% |
| Recent-form windows | 7, 15 and 30 days |
| Look-back on each sync | 3 days |
| Random seed | 42, set everywhere |
| Odds API key | Read from an environment variable (name set in `config.yaml`, default `ODDS_API_KEY`); never stored in the repo |

### Environment

Python 3.12. Core packages, pinned exactly in `requirements.txt`: pandas, numpy, pyarrow, duckdb, requests, pybaseball, scikit-learn, lightgbm, shap, pymc, arviz, scipy, matplotlib, pyyaml, pytest. The Stats API is called directly with `requests` (no client package). On macOS, LightGBM needs OpenMP (`brew install libomp`) and PyMC runs much faster with the Xcode command-line tools; `doctor` checks both. Optional: google-cloud-storage or google-cloud-bigquery for the cloud run.

### Data volumes

About 185,000 plate appearances and 700,000 pitches per regular season, so roughly 1.1 million plate appearances and 4 million pitches for 2021 to 2026. DuckDB handles this on a laptop; keep raw Statcast in Parquet partitioned by month and never load all pitches into pandas at once.

### MLB Stats API endpoints

| Need | Endpoint |
| --- | --- |
| Games for a date range, status, probable pitchers, lineups | `/api/v1/schedule?sportId=1&startDate=...&endDate=...&hydrate=probablePitcher,lineups`; also try `weather,officials` in the hydrate to avoid one feed call per game (verify in milestone 2) |
| Weather, venue, roof condition, umpires for one game | `/api/v1.1/game/{game_pk}/feed/live` (gameData.weather, gameData.venue, liveData.boxscore.officials); the fallback if the schedule hydrate does not carry them |
| Regular-season start and end dates | `/api/v1/seasons?sportId=1&season=...` (field names to verify) |
| Stadium coordinates, elevation, field orientation, dimensions, roof and turf | `/api/v1/venues?venueIds=...&hydrate=location,fieldInfo` (location: latitude, longitude, elevation, azimuth angle; fieldInfo: roof type, turf type, and every fence distance it provides, left line through right line) |
| Injury history | `/api/v1/transactions?startDate=...&endDate=...` |
| Player bio (bats, throws, birth date) | `/api/v1/people/{id}` |

Build `reference/stadiums.csv` from the venues endpoint once per season. Fence heights are not in the API; add them by hand for the parks where they matter (for example, the tallest left-field walls) or leave them blank.

### Today's lineups

Lineups are posted a few hours before first pitch. If `update` runs earlier, use a projected lineup (the team's most recent lineup against a starter of the same hand), mark it `lineup_confirmed = false` in the report, and rerun once lineups post. Probable pitchers come from the schedule endpoint; if a starter changes, rerun.

### Statcast event mapping (`outcomes.py`)

A plate appearance ends on the pitch whose Statcast `events` value is filled in. Map it to one of eight classes, or exclude it:

| Class | Statcast `events` values |
| --- | --- |
| strikeout | strikeout, strikeout\_double\_play |
| walk | walk, intent\_walk |
| hit\_by\_pitch | hit\_by\_pitch |
| single | single |
| double | double |
| triple | triple |
| home\_run | home\_run |
| out\_in\_play | field\_out, force\_out, grounded\_into\_double\_play, double\_play, triple\_play, fielders\_choice, fielders\_choice\_out, field\_error, sac\_fly, sac\_fly\_double\_play, other\_out |
| Excluded | sac\_bunt, sac\_bunt\_double\_play, catcher\_interf, truncated\_pa, and base-running events that end an inning without a result (caught stealing, pickoffs, and similar) |

Reaching on an error counts as an out in play, because it is not a hit for prop purposes. An `events` value not in this table is excluded and logged as a warning, so a new Statcast code is noticed rather than silently mislabeled; the run stops only if unknown values exceed 0.5% of a day's plate appearances. A test checks every value seen in the backfill.

### Stats API wind parsing (`weather.py`)

The game feed gives wind as text such as "12 mph, Out To CF". Split it into speed and direction, then convert the direction to an angle of travel relative to the line from home plate to center field (0° = straight out to center, positive toward right field):

| Direction text | Angle of travel |
| --- | --- |
| Out To CF | 0° |
| Out To RF | +45° |
| Out To LF | −45° |
| L To R | +90° |
| R To L | −90° |
| In From LF | +135° |
| In From RF | −135° |
| In From CF | 180° |
| Calm or 0 mph | Speed 0 |
| Varies, None or missing | Fall back to Open-Meteo |

For indoor and roof-closed games, set wind to 0 regardless of the text. Unknown direction text falls back to Open-Meteo and logs a warning with the raw string; a test covers every value above.

### Formulas

**Open-Meteo wind to field components.** Open-Meteo reports the direction the wind blows *from* (0° = from north), at 10 metres; request speed in mph. With the field bearing B (home plate to center field, from the venue's azimuth angle; confirm its definition against a park with a known orientation):

```latex
a = (d_{\text{from}} + 180^\circ) - B, \qquad \text{out} = v\cos a, \qquad \text{cross} = v\sin a
```

Positive *out* blows toward center field; positive *cross* blows toward right field. Stats API angles from the table above use the same two formulas with *a* taken directly from the table.

**Air density** (kg/m³), from temperature T (°C), dew point T\_d (°C) and station pressure p (hPa; use Open-Meteo's surface pressure, not sea-level pressure):

```latex
e = 6.1078 \times 10^{\frac{7.5\,T_d}{T_d + 237.3}}, \qquad \rho = \frac{100\,(p - e)}{287.05\,(T + 273.15)} + \frac{100\,e}{461.495\,(T + 273.15)}
```

For indoor and roof-closed games, use 22°C, 50% relative humidity, and the pressure for the stadium's elevation h (metres):

```latex
p = 1013.25\,(1 - 2.25577 \times 10^{-5}\,h)^{5.25588}
```

**Shrinkage of rates** (the simple version used before the PyMC model). For x events in n opportunities, league rate μ for that season, and a shrinkage constant k:

```latex
\hat{r} = \frac{x + k\,\mu}{n + k}
```

Starting values for k come from published stabilization research and are tuned later by walk-forward validation: hitter strikeout rate about 60 plate appearances, walk rate about 120, home run rate about 170; pitcher strikeout rate about 70 batters faced, walk rate about 170. Platoon splits shrink toward the player's overall rate plus the league's platoon effect, with a much larger k (start near 1,000 plate appearances).

**Odds conversion.**

- American to decimal: +A becomes 1 + A/100; −A becomes 1 + 100/A.
- Decimal to American: if d ≥ 2, +100(d − 1); otherwise −100/(d − 1).
- Implied probability: 1/d. Remove the bookmaker's margin on a two-way market by dividing each side's implied probability by their sum.
- Edge at a given price: *p* × d − 1. Minimum decimal odds to bet: (1 + required edge) / *p*.

**Return-from-injury fade.** Represent the return effect as exp(−g/10), where g is games played since activation, so it starts at 1 and fades smoothly; tune the 10 by validation.

**Roof status for today's retractable-roof games.** If the Stats API has not posted it, use a configurable default rule (for example, closed if rain is forecast or the temperature is below 55°F) and flag the prediction.

### Definition of done

The project is finished when all of the following are true (including a simulated new season, so it is ready for next year with no code changes):

1. A fresh clone installs from `requirements.txt`, and `python -m pytest` passes locally and in GitHub Actions.
2. The backfill loads 2021 to 2026 with no missing game dates, and running `ingest` twice changes nothing.
3. `python -m mlbmodel update` (or a double-click on update.command or update.bat) runs end to end on a normal in-season day: syncs finished games, passes the data checks, refreshes features, runs every due job (health checks, preseason, daily refit, weekly re-tune, monthly talent refit) through the gate with no other command, and writes `reports/YYYY-MM-DD.csv` and its readable version.
4. The daily report lists every core prop for every player in that day's lineups, with probability, fair odds, minimum odds to bet and three plain-language drivers; with an odds key set, it also shows current prices, edges and a best-bets list.
5. The 2026 walk-forward backtest is complete, with the ablation table, calibration curves for plate appearances and props, and the gate history.
6. The hot-hand and injury-return studies have results with intervals.
7. The README and final report explain the system, results and limitations to someone who never opens a notebook, and credit Baseball Savant, the MLB Stats API and Open-Meteo.

8) A simulated season rollover works with no code changes: running `update` on the first day of a new season triggers `preseason`, handles a rookie, a traded player and a new venue with defaults, and produces a report. `doctor` passes.

## Building with Claude Code

Claude Code in VS Code will build v2 one milestone at a time, guided by three files in the repo: this spec, a `CLAUDE.md` with the project rules, and v1 as a read-only reference.

**Setting up the folder**

- Export this doc as Markdown and save it in the repo root as `SPEC.md`, so Claude Code can read the full plan.
- Keep v1 in a sibling folder next to the repo: a parent folder holds `v1/` and `v2/` (the repo). Open the parent folder in VS Code so Claude Code can read v1 at `../v1`; because v1 sits outside the repo, its 62 MB of vendored libraries, models and predictions can never be committed to v2.
- Add `CLAUDE.md` to the repo root. Claude Code reads it at the start of every session.

**Suggested `CLAUDE.md`**

```markdown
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
```

**Working session by session**

1. Start each session with one milestone from the checklist, for example: "Read SPEC.md and CLAUDE.md, then plan milestone 2 before writing any code."
2. Review the plan, then let it build. Ask for tests first on anything involving dates, features or the sync cursor.
3. Read every diff before accepting it, run the tests yourself, and commit with a message that says what changed.
4. Run long jobs (the backfill, full backtests) yourself in the terminal, so rate limits or a crash do not stall a session.
5. When something breaks, give Claude Code the full error and the command you ran.

The resume lists Claude Code, and the Tigers posting asks for AI coding methods "without sacrificing quality." Your tests, reviews and commit history are that quality control, and you should be able to explain every module in an interview.

## Repo structure and deliverables

Start a new repo (for example, `mlb-pa-model`) and keep v1 as an archived reference. Its git history should show v2 being built step by step.

```
mlb-pa-model/
├── README.md
├── SPEC.md                       # this spec, exported as Markdown
├── CLAUDE.md                     # project rules for Claude Code
├── PROGRESS.md                   # milestone log kept by Claude Code
├── requirements.txt              # pinned; no vendored libraries
├── config.yaml                   # required edge, retrain cadence, seasons, odds API key name
├── pyproject.toml                # pytest settings (dependencies stay in requirements.txt)
├── update.command                # Mac double-click launcher
├── update.bat                    # Windows double-click launcher
├── .gitattributes                # line endings for the launchers
├── .github/workflows/
│   ├── tests.yml                 # pytest on every push
│   └── update.yml                # optional scheduled in-season update
├── mlbmodel/
│   ├── __main__.py               # command entry point
│   ├── config.py                 # loads and validates config.yaml; season window
│   ├── logs.py                   # log files and logs/last_run.json for the launchers
│   ├── ingest.py                 # Stats API + Statcast sync, cursor, upserts
│   ├── outcomes.py               # Statcast event -> 8 outcome classes
│   ├── weather.py                # Open-Meteo pulls, air density, wind vectors, roof logic
│   ├── parks.py                  # stadium table, park factors, park-adjusted HR model
│   ├── injuries.py               # transactions history, description parsing, severity
│   ├── leaderboards.py           # defense, framing, sprint speed, bat tracking
│   ├── features.py               # as-of feature tables (SQL in DuckDB)
│   ├── talent.py                 # PyMC hierarchical talent model
│   ├── model.py                  # LightGBM training and calibration
│   ├── simulate.py               # PA probabilities -> prop probabilities
│   ├── report.py                 # daily prop report: fair odds, minimum odds, drivers
│   ├── tracking.py               # stores reports, outcomes, calibration, CLV
│   ├── registry.py               # model versions and the evaluation gate
│   └── quality.py                # data-quality checks
├── reference/
│   └── stadiums.csv              # committed: built once, reviewed each season (folder created in milestone 6)
├── notebooks/
│   ├── 01_data_and_eda.ipynb
│   ├── 02_baseline_and_lightgbm.ipynb
│   ├── 03_talent_model.ipynb
│   ├── 04_backtest_2026.ipynb
│   ├── 05_hot_hand.ipynb
│   └── 06_injury_returns.ipynb
├── tests/
├── reports/                      # daily prop reports (CSV + HTML), gitignored
├── logs/                         # run logs and last_run.json, gitignored
├── models/                       # registry JSON (model files can live in cloud storage)
├── figures/
└── results/                      # ablation table, backtest metrics, research results
```

Do not commit the database or raw Statcast files; the backfill command rebuilds them.

**README, in this order:** a two-sentence summary with headline numbers; key findings; charts (calibration, ablation, hot-hand results); the update cycle; method; limitations; how to run it in a few commands; data credits (Baseball Savant, the MLB Stats API and Open-Meteo).

**Final report** in the same style as the xG report, centered on the 2026 walk-forward backtest and the hot-hand study.

## Milestones

Milestones 1 to 5 make a working project on their own; 6 to 14 make it the in-depth, Tigers-caliber version. Tick them off as you go.

- [ ] **1. Repo and environment.** New repo, `SPEC.md`, `CLAUDE.md`, v1 kept read-only in the sibling folder `../v1`, pinned requirements, tests workflow running. Done when a fresh clone installs and `pytest` passes in GitHub Actions.
- [ ] **2. Ingestion.** `ingest` with the cursor, three-day look-back, pending games and upserts; backfill 2021 to 2026. Done when running `ingest` twice changes nothing and `status` shows no gaps.
- [ ] **3. Plate-appearance table and outcomes.** Outcome mapping with its test; EDA notebook. Done when you can quote three facts about the data and every event maps to one class.
- [ ] **4. Core as-of features with leakage tests.** Talent, matchup and context features. Done when the leakage and doubleheader tests pass.
- [ ] **5. Baseline and LightGBM.** Walk-forward validation, first ablation rows, calibration curves. Done when LightGBM beats the baseline on log loss.
- [ ] **6. Stadiums, weather and parks.** Stadium table, Open-Meteo backfill, air density, wind vectors, roof logic, park factors, park-adjusted HR model. Done when the roof and weather-math tests pass and the ablation shows what the group adds.
- [ ] **7. Pitching and hitting detail.** Arsenal, fatigue, expected exit, bullpen, batted-ball and spray features, pitch-type matchups. Done when each group is in the ablation table and kept only if it helps.
- [ ] **8. Defense, umpires, schedule and injuries.** Leaderboards, umpire tendencies, travel, injury history and severity. Done when the injury-parsing test passes and each group has its ablation row.
- [ ] **9. Game simulation and props.** Expected PAs, Monte Carlo, prop probabilities, and the daily prop report with fair odds and minimum odds to bet. Done when the probability tests pass and prop calibration curves look sound.
- [ ] **10. Hierarchical talent model.** PyMC, strikeout rate first, then the others. Done when diagnostics pass and its estimates improve validation log loss.
- [ ] **11. Self-updating.** `update`, `retrain` with the gate, model registry, `predict`, and the update.command and update.bat launchers. Done when a simulated 2026 season runs end to end with daily gated refits and weekly re-tuning.
- [ ] **12. Cloud run (optional but valuable).** Scheduled workflow with the database in Google Cloud Storage or tables in BigQuery. Done when the update runs on GitHub's runners without your laptop.
- [ ] **13. Research studies.** The hot-hand study and the injury-return study. Done when you can state each result with numbers and explain the controls.
- [ ] **14. README and report.** Same standard as the xG project. Done when someone who never opens a notebook understands the results; then send the link for the Tigers resume.

## Resume and interview

On the Tigers resume this becomes the lead project, and it answers their hardest requirement (baseball data and sabermetrics) and their first named technique (hierarchical Bayesian models).

**Numbers to record as you go**

- Seasons, games and plate appearances in the database
- Walk-forward log loss for the baseline and LightGBM, and what each feature layer adds
- Prop calibration on the 2026 backtest
- Number of gated retrains and how many challengers were promoted
- The hot-hand result with its interval

**Bullet shapes to aim for** (brackets get your real results)

- Built a self-updating MLB plate-appearance model on \[N\] Statcast PAs (2021 to 2026), syncing after every game into DuckDB \[and BigQuery\]
- Combined a hierarchical Bayesian talent model (PyMC) with LightGBM; walk-forward log loss \[X\] vs. \[Y\] baseline, with prop probabilities from Monte Carlo simulation
- Tested the hot hand across \[N\] PAs; after controlling for talent and matchup, recent form \[did / did not\] predict outcomes

**What the Tigers will see, mapped to their posting**

| Posting asks for | Where this project shows it |
| --- | --- |
| Baseball data and sabermetric analysis | Statcast plate appearances, xwOBA, barrels, platoon splits, park factors |
| Bayesian hierarchical models, boosting, ensembles | PyMC talent model, LightGBM, simulation |
| Productionize statistical models | Incremental sync, model registry, evaluation gate, CI tests |
| Integrate AI coding methods | Built with Claude Code, verified by tests |
| SQL and relational databases | DuckDB feature tables in SQL |
| Cloud computing (preferred) | Scheduled cloud runs with Google Cloud Storage or BigQuery |
| Causal inference in quasi-experimental settings (preferred) | The hot-hand study's controls for talent and matchup |

**Questions to prepare:** why model plate appearances instead of games; how the as-of rule prevents leakage; why the evaluation gate exists; what shrinkage does for a 60-PA hitter; and why the hot-hand result is or is not causal.
