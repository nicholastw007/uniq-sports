"""Fetch every CollegeFootballData (CFBD) dataset the UNIQ pipeline reads, into the paths the scripts expect.

API key: set CFBD_API_KEY in the environment (or in a local, git-ignored .env file as CFBD_API_KEY=...).

Layout written (all git-ignored):
  hist/games{Y}.json, hist/adv{Y}.json, hist/lines{Y}.json        backtest.py, lines/QB studies, build
  hist/adv{first year - 1}.json  (e.g. adv2019)                    backtest.py: prior for the first season
  hist/games{Y}_post.json, hist/lines{Y}_post.json                 postseason (bowls, playoff): playoff_build.py
  pre/Talent{Y}.json, pre/Returning{Y}.json, pre/Transfer{Y}.json  prior2.py
  players_raw/{Pass,Rush,Rec,Def,Int,Kick,PPA,Usage,Rankings}{Y}.txt   players_build.py
  qbdata/QB{Y}w{W}.txt  (one game per line; seasons >= --qb-from)  qb*.py
  hist/plays/{Y}w{WW}.json.gz, hist/drives{Y}.json.gz, hist/havoc{Y}.json   team_adv.py (play-by-play team stats)
  hist/defbox/{Y}w{WW}.json.gz  (defensive box scores, seasons >= PBU_FROM)  pbu_build.py (games played, name matching)
  raw/games.json, raw/adv.json, raw/adv{CUR-1}.json, raw/teams.json, raw/totals.json   engine.py, build.py

Completed past seasons are only downloaded once (use --force to re-download). Current-season files are
refreshed on every run; for weekly data only missing weeks plus the most recent completed weeks are fetched
(REFRESH_WEEKS: the last 3 for plays and defensive box scores, so provider corrections are picked up; the
latest 1 for QB box scores). Files ending in .gz are written gzip-compressed (play-by-play is ~6 MB of JSON per week).

Examples:
  python fetch_cfbd.py                       # everything, 2020..2026
  python fetch_cfbd.py --only games adv lines qb raw
  python fetch_cfbd.py --years 2026 --dry-run
"""
import argparse, gzip, json, os, shutil, sys, time

import requests

BASE = "https://api.collegefootballdata.com"
FIRST, CUR = 2020, 2026
QB_FROM = 2024   # qbw.py turns on current-QB weighting for every season it finds QB files for, so keep this as-is
PBU_FROM = 2026  # play-by-play names the defender on pass breakups reliably only from 2026 (pbu_build.py)
REG = {"seasonType": "regular"}
NO_GT = {"excludeGarbageTime": "true"}   # the model was tuned on garbage-time-filtered data

# name -> (output path template, endpoint, extra params). {y} is the season.
SEASON_SETS = {
    "games":    ("hist/games{y}.json", "/games", {"classification": "fbs", **REG}),
    "adv":      ("hist/adv{y}.json", "/stats/game/advanced", {**REG, **NO_GT}),
    "lines":    ("hist/lines{y}.json", "/lines", REG),
    "talent":   ("pre/Talent{y}.json", "/talent", {}),
    "returning": ("pre/Returning{y}.json", "/player/returning", {}),
    "portal":   ("pre/Transfer{y}.json", "/player/portal", {}),
    "pass":     ("players_raw/Pass{y}.txt", "/stats/player/season", {"category": "passing", **REG}),
    "rush":     ("players_raw/Rush{y}.txt", "/stats/player/season", {"category": "rushing", **REG}),
    "rec":      ("players_raw/Rec{y}.txt", "/stats/player/season", {"category": "receiving", **REG}),
    "def":      ("players_raw/Def{y}.txt", "/stats/player/season", {"category": "defensive", **REG}),
    "int":      ("players_raw/Int{y}.txt", "/stats/player/season", {"category": "interceptions", **REG}),
    "kick":     ("players_raw/Kick{y}.txt", "/stats/player/season", {"category": "kicking", **REG}),
    "ppa":      ("players_raw/PPA{y}.txt", "/ppa/players/season", {**REG, **NO_GT}),
    "usage":    ("players_raw/Usage{y}.txt", "/player/usage", NO_GT),
    "rankings": ("players_raw/Rankings{y}.txt", "/rankings", {}),   # players_build.py filters to regular season
    "drives":   ("hist/drives{y}.json.gz", "/drives", {"classification": "fbs", **REG}),
    "havoc":    ("hist/havoc{y}.json", "/stats/game/havoc", REG),
}
# Weekly data: name -> (output path template, endpoint, extra params, one-record-per-line). {y} season, {w} week.
WEEKLY = {
    "qb":    ("qbdata/QB{y}w{w}.txt", "/games/players", {"category": "passing", **REG}, True),
    "plays": ("hist/plays/{y}w{w:02d}.json.gz", "/plays", {"classification": "fbs", **REG}, False),
    "defbox": ("hist/defbox/{y}w{w:02d}.json.gz", "/games/players", {"category": "defensive", "classification": "fbs", **REG}, False),
}
# How many of the current season's most recent completed weeks to re-download on every run, even if already on disk.
# The provider corrects play-by-play and box scores for a while after games, so plays and box scores refresh 3 weeks.
REFRESH_WEEKS = {"qb": 1, "plays": 3, "defbox": 3}
# Postseason (bowls, playoff) for every season, kept apart so the regular-season files the models read are unchanged.
# Past seasons are fetched once; the current season refreshes every run like its other files.
POST_SETS = {
    "games": ("hist/games{y}_post.json", "/games", {"classification": "fbs", "seasonType": "postseason"}),
    "lines": ("hist/lines{y}_post.json", "/lines", {"seasonType": "postseason"}),
}
GROUPS = {"players": ["pass", "rush", "rec", "def", "int", "kick", "ppa", "usage", "rankings"],
          "prior": ["talent", "returning", "portal"],
          "pbp": ["plays", "drives", "havoc", "defbox"]}
SPECIAL = ["raw"]   # current-season engine inputs under raw/


def load_dotenv(path=".env"):
    if not os.path.exists(path):
        return
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


class Client:
    def __init__(self, key, dry_run=False, retries=4):
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {key}", "Accept": "application/json"})
        self.dry_run, self.retries, self.calls = dry_run, retries, 0

    def get(self, endpoint, params):
        if self.dry_run:
            print(f"  [dry-run] GET {endpoint} {params}")
            return []
        for attempt in range(self.retries + 1):
            self.calls += 1
            try:
                r = self.s.get(BASE + endpoint, params=params, timeout=60)
            except requests.RequestException as e:
                err = str(e)
            else:
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (401, 403):
                    sys.exit(f"CFBD refused the API key ({r.status_code}): check CFBD_API_KEY. {r.text[:200]}")
                if r.status_code not in (429, 500, 502, 503, 504):
                    raise RuntimeError(f"GET {endpoint} {params} -> {r.status_code}: {r.text[:300]}")
                err = f"HTTP {r.status_code}"
            if attempt < self.retries:
                wait = 2 ** attempt * 2
                print(f"  {err}; retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
        raise RuntimeError(f"GET {endpoint} {params} failed after {self.retries + 1} attempts: {err}")


def write(path, data, jsonl=False):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with (gzip.open(tmp, "wt") if path.endswith(".gz") else open(tmp, "w")) as f:
        if jsonl:
            f.write("".join(json.dumps(x) + "\n" for x in data))
        else:
            json.dump(data, f)
    os.replace(tmp, path)


def fetch_season_set(c, name, y, cur, force, table=SEASON_SETS):
    tmpl, endpoint, extra = table[name]
    path = tmpl.format(y=y)
    if os.path.exists(path) and y < cur and not force:
        return
    data = c.get(endpoint, {"year": y, **extra})
    if c.dry_run:
        return
    write(path, data)
    print(f"  {path}: {len(data)} rows")


def completed_weeks(y):
    p = f"hist/games{y}.json"
    if not os.path.exists(p):
        return []
    return sorted({g["week"] for g in json.load(open(p)) if g.get("completed")})


def fetch_weekly(c, name, y, cur, force):
    tmpl, endpoint, extra, jsonl = WEEKLY[name]
    weeks = completed_weeks(y)
    if not weeks and c.dry_run:
        print(f"  [dry-run] {name} {y}: weeks come from hist/games{y}.json once it exists")
    recent = set(weeks[-REFRESH_WEEKS.get(name, 1):]) if y == cur else set()
    for wk in weeks:
        path = tmpl.format(y=y, w=wk)
        if os.path.exists(path) and not force and wk not in recent:
            continue
        data = c.get(endpoint, {"year": y, "week": wk, **extra})
        if c.dry_run:
            continue
        write(path, data, jsonl=jsonl)
        print(f"  {path}: {len(data)} rows")


def fetch_raw(c, cur):
    """engine.py reads the current season from raw/: reuse hist/ copies instead of spending API calls."""
    for src, dst in ((f"hist/games{cur}.json", "raw/games.json"), (f"hist/adv{cur}.json", "raw/adv.json"),
                     (f"hist/adv{cur - 1}.json", f"raw/adv{cur - 1}.json")):
        if not os.path.exists(src):
            print(f"  skip {dst}: {src} missing (fetch 'games'/'adv' for {cur - 1}-{cur} first)", file=sys.stderr)
            continue
        if not c.dry_run:
            os.makedirs("raw", exist_ok=True)
            shutil.copyfile(src, dst)
            print(f"  {dst} <- {src}")
    for path, endpoint in (("raw/teams.json", "/teams/fbs"), ("raw/totals.json", "/stats/season")):
        data = c.get(endpoint, {"year": cur})
        if not c.dry_run:
            write(path, data)
            print(f"  {path}: {len(data)} rows")


def parse_years(s):
    if "-" in s:
        a, b = s.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in s.split(",")]


def main(argv=None):
    allowed = list(SEASON_SETS) + list(WEEKLY) + list(GROUPS) + SPECIAL
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--years", default=f"{FIRST}-{CUR}", help="e.g. 2020-2026 or 2024,2026 (default %(default)s)")
    ap.add_argument("--current", type=int, default=CUR, help="current season; always refreshed (default %(default)s)")
    ap.add_argument("--qb-from", type=int, default=QB_FROM, help="first season to pull QB box scores (default %(default)s)")
    ap.add_argument("--only", nargs="+", choices=allowed, metavar="SET",
                    help="datasets to fetch: " + ", ".join(allowed))
    ap.add_argument("--force", action="store_true", help="re-download past seasons that already exist")
    ap.add_argument("--dry-run", action="store_true", help="print requests without calling the API")
    a = ap.parse_args(argv)

    load_dotenv()
    key = os.environ.get("CFBD_API_KEY", "").strip()
    if not key and not a.dry_run:
        sys.exit("CFBD_API_KEY is not set. Export it (export CFBD_API_KEY=...) or put it in .env.")

    want = a.only or allowed
    expanded = list(dict.fromkeys(s for w in want for s in GROUPS.get(w, [w])))
    sets = [s for s in expanded if s in SEASON_SETS]
    weekly = [s for s in expanded if s in WEEKLY]
    years = parse_years(a.years)
    c = Client(key, dry_run=a.dry_run)

    failures = []
    def run(label, fn, *args):
        try:
            fn(*args)
        except RuntimeError as e:   # one missing dataset (e.g. no portal data that year) shouldn't stop the rest
            failures.append(label)
            print(f"  ERROR {label}: {e}", file=sys.stderr)

    if "adv" in sets:   # backtest.py builds each season's prior from the previous season's advanced stats
        y = min(years) - 1
        print(f"Season {y} (prior for {y + 1})")
        run(f"adv {y}", fetch_season_set, c, "adv", y, a.current, a.force)
    for y in years:
        print(f"Season {y}")
        for name in sets:
            run(f"{name} {y}", fetch_season_set, c, name, y, a.current, a.force)
            if name in POST_SETS:
                run(f"{name} {y} postseason", fetch_season_set, c, name, y, a.current, a.force, POST_SETS)
        for name in weekly:
            if (name == "qb" and y < a.qb_from) or (name == "defbox" and y < PBU_FROM):
                continue
            run(f"{name} {y}", fetch_weekly, c, name, y, a.current, a.force)
    if "raw" in want:
        print(f"Current season inputs (raw/, {a.current})")
        run("raw", fetch_raw, c, a.current)

    print(f"Done: {c.calls} API calls" + (f", {len(failures)} failed: {', '.join(failures)}" if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
