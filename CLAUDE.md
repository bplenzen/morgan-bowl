# CLAUDE.md

Fantasy football luck analytics for Sleeper leagues, published as a static site on
GitHub Pages. README.md has the overview; this file has what an agent needs to work here.

## Commands

```bash
uv sync                                  # install (Python 3.13 via uv)
uv run morgan-bowl build                 # fetch -> load -> dbt build -> export
uv run morgan-bowl fetch|load|transform|export
uv run pytest                            # Python + fixture-league dbt tests
uv run ruff check . && uv run ruff format .
cd dbt && uv run dbt build --select fct_luck+   # after `morgan-bowl load`
cd site && npm run dev | npm run build | npm run check
```

`site/` needs `site/src/data/` from `uv run morgan-bowl build` (or `export`) first.

## How data flows

1. `src/morgan_bowl/fetch.py` downloads every season of every league in `leagues.yml`
   into `data/raw/*.ndjson`. `discover.py` finds older seasons via `previous_league_id`
   and newer ones by searching members' leagues for the renewal.
2. `load.py` loads them into DuckDB schema `raw` with explicit column types
   (`RAW_TABLES`). Add a column there first when you need a new Sleeper field.
3. dbt (`dbt/`) builds staging views and mart tables in `main`. Every model carries
   `league_id`; one build covers all leagues and seasons.
4. `export.py` writes `site/src/data/index.json` and one `seasons/<slug>-<season>.json`
   per league season. `site/src/lib/types.ts` mirrors those shapes: update both together.
5. Astro renders pages at build time; `site/src/scripts/charts.ts` draws the charts in the
   browser with Observable Plot.

## Rules that matter

- **Final vs. live.** `is_final` is false for an in-progress week. Luck metrics
  (`fct_luck`, `fct_schedule_swap`, awards) use final regular-season weeks only; brackets
  and live scores may use live weeks.
- **Regular season vs. playoffs** comes from `playoff_week_start`. In playoff weeks teams
  with a bye or already eliminated have no `matchup_id`. Never assume N/2 games a week.
- **Never hardcode league size**, playoff format or week counts; read them from
  `stg_leagues`.
- **Consolation brackets:** Sleeper's bracket `w` is the team that *advances*; in a
  toilet-bowl bracket that is the lower scorer. Decide game winners by points there.
- `dbt/tests/assert_record_matches_sleeper.sql` is the parity check against Sleeper's
  official records. If it fails, the bug is ours.
- Add a dbt data test or a case in `tests/test_models.py` (hand-checked fixture league)
  for any new metric.

## Site and charts

- Colors are CSS variables in `site/src/styles/global.css`: a validated blue/red
  diverging pair with a gray midpoint and a one-hue blue ramp, with separate dark-mode
  steps. Charts read them at draw time; don't hardcode hex values in chart code.
- Team identity is never a color (leagues have more than 8 teams); use position and labels.
- Plot's `dx`, `textAnchor` and `fontWeight` are constants per mark, not per row: split
  into several marks to vary them.
- Base path is `/morgan-bowl` (GitHub Pages project site). Build links with `href()` from
  `site/src/lib/data.ts`.

## CI

`.github/workflows/site.yml` builds and tests every push and publishes `main` to Pages,
plus scheduled refreshes. A failed build leaves the last good site live.
