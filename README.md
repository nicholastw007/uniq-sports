# UNIQ Sports

Prototype of UNIQ Sports, starting with college football: proprietary power ratings (UNIQ Power Rating v2.1),
opponent-adjusted efficiency, projections, matchups with QB-quality adjustment, history (2020–2026),
conferences, and player stats/compare.

## Layout
- `fetch_cfbd.py`: downloads the CFBD data into the git-ignored data folders (see Data)
- `backtest.py`: core rating engine (ridge opponent adjustment, margin model, blend, preseason prior)
- `prior2.py`, `bt_v2.py`, `tune*.py`: v2 preseason prior and tuning
- `lines_bt.py`, `final_bt.py`, `mkv2.py`: backtests vs Elo and the betting market
- `qb*.py`: QB-quality line adjustment and QB-watch
- `build.py` → `add_market.py` → `qb_apply.py` → `tester_data.py`: current-season app data
- `history_build.py`: past seasons → `site/seasons/<year>.json`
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
