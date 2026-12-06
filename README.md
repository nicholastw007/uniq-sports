# UNIQ Sports

Prototype of UNIQ Sports, starting with college football: proprietary power ratings (UNIQ Power Rating v2.1),
opponent-adjusted efficiency, projections, matchups with QB-quality adjustment, history (2020–2026),
conferences, and player stats/compare.

## Layout
- `update.py`: runs the whole current-season pipeline (fetch → build → … → site/ and site_tester/); stops at the first failing step
- `tester_site.py`: rebuilds `site_tester/` from `out/uniq_tester.json` and copies of `site/seasons` and `site/players`
- `fetch_cfbd.py`: downloads the CFBD data into the git-ignored data folders (see Data)
- `backtest.py`: core rating engine (ridge opponent adjustment, margin model, blend, preseason prior)
- `prior2.py`, `bt_v2.py`, `tune*.py`: v2 preseason prior and tuning
- `lines_bt.py`, `final_bt.py`, `mkv2.py`: backtests vs Elo and the betting market
- `qb*.py`: QB-quality line adjustment and QB-watch
- `build.py` → `add_market.py` → `qb_apply.py` → `tester_data.py`: current-season app data
- `history_build.py`: past seasons → `site/seasons/<year>.json`
- `pbu_build.py`: per-player pass breakups from play-by-play (PBUs, drive-stopping and red zone PBUs, EPA prevented, ball production per game, opponent-adjusted), 2026 on; earlier play-by-play rarely names the defender
- `targets_build.py`: per-player receiving targets from play-by-play for WR/TE/RB (targets, catch rate, yards and EPA per target, red zone and 3rd-down targets), 2025 on; no drops, since the play text doesn't record them
- `playoff_build.py`: UNIQ Playoff brackets, game cards and 10,000-run title odds for every season → `site/playoff/<year>.json` (formats in `formats/`, optional seed overrides in `playoff/`; stops the update if a bracket disagrees with the real playoff games). Tests: `python tests/test_playoff.py`
- `team_adv.py`: play-by-play team stats (explosives, red zone, down-and-distance, drives, havoc, success rate, line yards, stuff rate), raw and opponent-adjusted with national ranks, for every season; shown in each team page's Advanced section and the Stats leaderboard
- `players_build.py` → `players_extra.py`: player data → `site/players/`
- `patch_*.py`: one-off template patches (already applied)
- `site/`: working app (template.html → index.html); `site_tester/`: tester build with Vegas comparison + feedback
- `out/`: model outputs (params, prior, backtest results)

## Data
Raw data comes from the CollegeFootballData API (free tier) and isn't committed (see `.gitignore`).
`fetch_cfbd.py` downloads every dataset the scripts read into `hist/`, `pre/`, `players_raw/`, `qbdata/` and `raw/`:

```
export CFBD_API_KEY=...          # or CFBD_API_KEY=... in a local .env (git-ignored)
python fetch_cfbd.py             # all datasets, 2020-2026
python fetch_cfbd.py --only games adv lines qb raw   # weekly in-season refresh
python fetch_cfbd.py --dry-run   # list the requests without calling the API
```

It also pulls the season before the first one requested (`hist/adv2019.json`, for the 2020 prior) and current-season
postseason games and lines (`hist/games{Y}_post.json`, `hist/lines{Y}_post.json`).
Past seasons are downloaded once (`--force` re-downloads them); the current season (`--current`, default 2026) is
refreshed on every run. A full first pull is about 150 calls; a weekly refresh is about 20.
The API key is never stored in the repo.

## Automatic updates
`.github/workflows/update.yml` runs `python update.py` every Sunday at 10am Eastern and daily at 10am Eastern from
Dec 13 to Jan 20, then commits any changes under `site/`, `site_tester/` and `out/` and redeploys both sites to Vercel. It can also be started by hand from the
Actions tab ("Update site data" → Run workflow). It needs a repository secret named `CFBD_API_KEY`
(Settings → Secrets and variables → Actions). Raw CFBD downloads are cached between runs; on a cache miss,
`update.py` backfills the past seasons once (about 125 API calls), otherwise a run is about 20 calls.
Advanced game stats, player PPA and usage are fetched with `excludeGarbageTime=true`, matching the data the model
was tuned on.

## Hosting (Vercel)
The workflow deploys `site/` to the Vercel project `uniq-sports` and `site_tester/` to `uniq-sports-tester`
(both created on the first deploy) whenever it commits new data, and on every manual run. It needs a repository
secret `VERCEL_TOKEN` (a Vercel access token); without it the deploy step is skipped with a warning.
Play-by-play (`/plays`, one call per week), drives and box-score havoc are stored gzip-compressed under
`hist/` (about 7 MB per season); weekly runs fetch only new weeks plus the latest one.
