# UNIQ Sports

Prototype of UNIQ Sports, starting with college football: proprietary power ratings (UNIQ Power Rating v2.1),
opponent-adjusted efficiency, projections, matchups with QB-quality adjustment, history (2020–2026),
conferences, and player stats/compare.

## Layout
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
Raw data came from the CollegeFootballData API (free tier) and isn't committed (see `.gitignore`).
The API key is never stored in the repo; use an environment variable (e.g. `CFBD_API_KEY`) in the backend.
