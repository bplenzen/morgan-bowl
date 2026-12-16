# Morgan Bowl: fantasy football luck

Who's lucky, who's good, and who got robbed, for our Sleeper leagues. Every week each
score is compared with every team in the league, not just the opponent. That all-play
record is the record a team deserved; the gap between it and the actual record is luck.

**Site:** https://bplenzen.github.io/morgan-bowl/ (rebuilt automatically, free)

Each league page has the playoff and consolation brackets with live scores, a sortable
standings-and-luck table, a luck ledger, record vs. deserved record, a week-by-week
heat map, a "what if you had their schedule?" matrix, and weekly awards. Past seasons
are kept.

## How it works

```
Sleeper API ──fetch──> data/raw/*.ndjson ──load──> DuckDB (raw schema)
     ──dbt build──> marts (+ data tests) ──export──> site/src/data/*.json
     ──Astro build──> static site ──> GitHub Pages
```

- **No state for the current season.** Every run downloads it from Sleeper (about 25
  small requests) and rebuilds from scratch. Nothing is committed back by CI, so there is
  no cache, database file or push token to go stale.
- **Finished seasons are locked.** Once a season is over its raw data is archived in
  `archive/<league>/<season>/` with SHA-256 checksums and never fetched again, so a
  renamed team or a deleted league on Sleeper can't change it. Each archived season also
  has `expected.json`, exactly what the site shows for it: the build fails if any number
  or name in a finished season changes.
- **One config file.** `leagues.yml` lists each league once. Past seasons are found by
  following Sleeper's `previous_league_id` links, and next season's renewal is found
  automatically, so the file doesn't need editing each year.
- **Checked against Sleeper.** Every build fails (and the live site keeps its last good
  version) if our records or points disagree with Sleeper's official numbers, if a week
  is missing a team, or if luck doesn't net to zero across the league.
- **GitHub Actions** builds every push, refreshes `main` every morning and every 30
  minutes during NFL game windows, and publishes to GitHub Pages. Public repos get
  Actions and Pages for free.

## Run it locally

Needs [uv](https://docs.astral.sh/uv/) and Node 22+.

```bash
uv sync                      # Python 3.13, dbt, DuckDB
uv run morgan-bowl build     # fetch -> load -> dbt build -> export JSON
cd site && npm install && npm run dev
```

Then open http://localhost:4321/morgan-bowl/.

Individual steps: `uv run morgan-bowl fetch | load | transform | export`.
The DuckDB file is `data/warehouse.duckdb` if you want to query it directly.

## Tests

```bash
uv run pytest            # unit tests, a hand-checked 4-team league, and archived seasons
                         # rebuilt offline and compared with their locked snapshots
uv run ruff check . && uv run ruff format --check .
cd site && npm run check # TypeScript / Astro
```

`uv run morgan-bowl build` also runs every dbt data test against the real leagues.

## When a season ends

After the championship is final, archive the season and lock its snapshot:

```bash
uv run morgan-bowl build      # the build log warns about finished, unarchived seasons
uv run morgan-bowl archive    # copies them into archive/
uv run morgan-bowl build
uv run morgan-bowl snapshot   # writes archive/<league>/<season>/expected.json
git add archive && git commit -m "Archive the 2026 season"
```

If a code change is meant to change a finished season (a bug fix), the build will fail
and say so. Run `uv run morgan-bowl snapshot --update` and commit the reviewed diff of
`expected.json` with the fix.

## Add a league

Add an entry to `leagues.yml` with a URL slug and any season's Sleeper league ID (the
long number in `https://sleeper.com/leagues/<id>`), then push.

## Setup notes

- **GitHub Pages:** Settings → Pages → Source: **GitHub Actions** (one time).
- **Scheduled runs pause after 60 days without commits** in a public repo. GitHub emails
  a warning; re-enable it from the Actions tab (or push any commit) before next season.
- Dependabot opens monthly grouped PRs for Python, npm and Actions updates; the build
  runs the whole pipeline on each one.

## Layout

| Path | What |
| --- | --- |
| `leagues.yml` | Leagues to publish |
| `archive/` | Frozen raw data and locked output for finished seasons |
| `src/morgan_bowl/` | Sleeper client, league discovery, fetch, load, export, CLI |
| `dbt/models/staging/` | Typed views over the raw Sleeper data |
| `dbt/models/marts/` | `fct_matchups`, `fct_luck`, `fct_schedule_swap`, `fct_bracket`, `fct_weekly_awards`, `dim_league_seasons` |
| `dbt/tests/` | Data tests, including parity with Sleeper's official records |
| `tests/` | pytest suite |
| `site/` | Astro + Observable Plot static site |
| `.github/workflows/site.yml` | Build, test and publish |

The previous version (Poetry, per-week tables, GitLab CI mirrored to GitHub, Streamlit,
draft analytics) is in the git history before the `rebuild-2026` branch.
