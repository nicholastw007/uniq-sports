"""UNIQ Advanced: play-by-play team stats for every season, raw and opponent-adjusted, with national ranks.

Inputs (fetch_cfbd.py): hist/plays/{Y}w{WW}.json.gz, hist/drives{Y}.json.gz, hist/havoc{Y}.json, hist/adv{Y}.json
Writes t["adv"] onto each team in site/seasons/{Y}.json (past seasons) and out/uniq_cfb_2026.json (current), and
the stat definitions to out/uniq_cfb_2026.json meta["adv"]. Run after history_build.py, which rewrites both.

Every stat is measured from the offense's side, one value per team-game. A team's defensive number is what
opponents' offenses did against it (havoc: offense = havoc suffered, defense = havoc created). Opponent
adjustment uses the same ridge model as backtest.py (B.ridge_units: offense and opponent-defense effects, home
field, FCS group effect), with each stat's weights rescaled to the average plays per game so low-volume stats
(e.g. red zone trips) are not shrunk harder than per-play stats. Adjusted values are shown on the raw scale:
FBS average plus the team's effect. Play-by-play stats skip garbage time (CFBD's definition), matching the
garbage-time-filtered advanced stats.
"""
import collections, glob, gzip, json, os
import numpy as np
import backtest as B

SEASONS = B.SEASONS + [2026]
CUR = 2026
GARBAGE = {2: 38, 3: 28, 4: 22}           # score margin above which a quarter's play is garbage time
RUN = {"Rush", "Rushing Touchdown"}
COMPLETION = {"Pass Reception", "Passing Touchdown"}
PASS = COMPLETION | {"Pass Incompletion", "Sack", "Pass Interception Return", "Interception", "Interception Return Touchdown"}
SCRIMMAGE = RUN | PASS | {"Fumble Recovery (Own)", "Fumble Recovery (Opponent)", "Fumble Return Touchdown", "Safety"}
TURNOVER = {"Pass Interception Return", "Interception", "Interception Return Touchdown",
            "Fumble Recovery (Opponent)", "Fumble Return Touchdown"}
OFF_TD = {"Rushing Touchdown", "Passing Touchdown"}
SKIP_DRIVES = {"END OF HALF", "END OF GAME", "END OF 4TH QUARTER", "Uncategorized", "KICKOFF"}
BUCKETS = (("s", 1, 3), ("m", 4, 6), ("l", 7, 99))

# key, label, group, format, higher is better for an offense, description, short label (leaderboard column)
DEFS = [
    ("sr", "Success rate", "Efficiency", "pct", True, "Share of plays that gain 50% of the needed yards on 1st down, 70% on 2nd, 100% on 3rd/4th.", "Success"),
    ("ly", "Line yards per carry", "Efficiency", "f2", True, "Rushing yards credited to the offensive line (0–4 yds full, 5–10 yds half, losses 120%).", "Line yds"),
    ("stuff", "Stuff rate", "Efficiency", "pct", False, "Share of runs stopped at or behind the line of scrimmage.", "Stuff"),
    ("xrun", "Explosive runs (10+ yds) per game", "Explosiveness", "f1", True, "Runs of 10 or more yards per game.", "Expl. runs/g"),
    ("xpass", "Explosive passes (20+ yds) per game", "Explosiveness", "f1", True, "Completions of 20 or more yards per game.", "Expl. passes/g"),
    ("rzTD", "Red zone TD %", "Red zone", "pct", True, "Drives reaching the opponent's 20 that end in a touchdown.", "RZ TD"),
    ("rzSc", "Red zone scoring %", "Red zone", "pct", True, "Red zone trips that end in a touchdown or field goal.", "RZ score"),
    ("rzRun", "Red zone TD % by run", "Red zone", "pct", True, "Red zone trips that end in a rushing touchdown.", "RZ run TD"),
    ("rzPass", "Red zone TD % by pass", "Red zone", "pct", True, "Red zone trips that end in a passing touchdown.", "RZ pass TD"),
    ("d3s", "3rd down, 1–3 yds to go", "Downs", "pct", True, "Conversion rate on 3rd down needing 1–3 yards.", "3rd 1–3"),
    ("d3m", "3rd down, 4–6 yds to go", "Downs", "pct", True, "Conversion rate on 3rd down needing 4–6 yards.", "3rd 4–6"),
    ("d3l", "3rd down, 7+ yds to go", "Downs", "pct", True, "Conversion rate on 3rd down needing 7 or more yards.", "3rd 7+"),
    ("d4s", "4th down, 1–3 yds to go", "Downs", "pct", True, "Conversion rate on 4th-down attempts needing 1–3 yards.", "4th 1–3"),
    ("d4m", "4th down, 4–6 yds to go", "Downs", "pct", True, "Conversion rate on 4th-down attempts needing 4–6 yards.", "4th 4–6"),
    ("d4l", "4th down, 7+ yds to go", "Downs", "pct", True, "Conversion rate on 4th-down attempts needing 7 or more yards.", "4th 7+"),
    ("ppd", "Points per drive", "Drives", "f2", True, "Offensive points per drive (TD 6–8 as scored, FG 3), excluding end-of-half drives.", "Pts/drive"),
    ("fp", "Avg. starting field position", "Drives", "fp", True, "Average yard line where drives start (Own 30 = 30 yards from own goal line).", "Start pos."),
    ("p40", "Points per trip inside the 40", "Drives", "f2", True, "Points per drive that reaches the opponent's 40.", "Pts/trip 40"),
    ("havoc", "Havoc rate", "Havoc", "pct", False, "Plays with a tackle for loss, forced fumble, interception or pass breakup. Offense: havoc suffered; defense: havoc created.", "Havoc"),
    ("havF7", "Front-seven havoc rate", "Havoc", "pct", False, "Havoc plays made by defensive linemen and linebackers.", "F7 havoc"),
    ("havDB", "Defensive-back havoc rate", "Havoc", "pct", False, "Havoc plays made by defensive backs.", "DB havoc"),
]
KEYS = [d[0] for d in DEFS]
HIGH = {d[0]: d[4] for d in DEFS}


def garbage(period, margin):
    return period in GARBAGE and abs(margin) > GARBAGE[period]


def load_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def collect(y):
    """-> {stat: {(gameId, offense): [num, den]}}, {(gameId, offense): defense}"""
    s = B.S[y]
    done = {g["id"] for g in s.done}
    acc = {k: collections.defaultdict(lambda: [0.0, 0.0]) for k in KEYS}
    opp = {}

    # advanced game stats (already garbage-time filtered)
    for r in s.a:
        if r["gameId"] not in done or not r["offense"].get("plays"):
            continue
        key, o = (r["gameId"], r["team"]), r["offense"]
        opp[key] = r["opponent"]
        if o.get("successRate") is not None:
            acc["sr"][key] = [o["successRate"] * o["plays"], o["plays"]]
        if o.get("lineYards") and o.get("lineYardsTotal"):
            carries = o["lineYardsTotal"] / o["lineYards"]
            acc["ly"][key] = [o["lineYardsTotal"], carries]
            if o.get("stuffRate") is not None:
                acc["stuff"][key] = [o["stuffRate"] * carries, carries]

    # plays
    drive_min = {}                 # driveId -> closest yardsToGoal reached on a scrimmage play
    drive_td = {}                  # driveId -> "run" / "pass" for offensive touchdowns
    for path in sorted(glob.glob(f"hist/plays/{y}w*.json.gz")):
        for p in load_gz(path):
            if p["gameId"] not in done or p["playType"] not in SCRIMMAGE:
                continue
            if "kneel" in (p.get("playText") or "").lower():
                continue
            did, ytg = p["driveId"], p.get("yardsToGoal")
            if ytg is not None:
                drive_min[did] = min(drive_min.get(did, 100), ytg)
            if p["playType"] in OFF_TD:
                drive_td[did] = "run" if p["playType"] == "Rushing Touchdown" else "pass"
            if garbage(p["period"], (p.get("offenseScore") or 0) - (p.get("defenseScore") or 0)):
                continue
            key = (p["gameId"], p["offense"]); opp[key] = p["defense"]
            t, gain = p["playType"], p.get("yardsGained") or 0
            acc["xrun"][key][1] = acc["xpass"][key][1] = 1           # one game
            if t in RUN and gain >= 10: acc["xrun"][key][0] += 1
            if t in COMPLETION and gain >= 20: acc["xpass"][key][0] += 1
            down, dist = p.get("down"), p.get("distance") or 0
            if down in (3, 4) and dist >= 1:
                b = next(n for n, lo, hi in BUCKETS if lo <= dist <= hi)
                conv = t in OFF_TD or (t not in TURNOVER and gain >= dist)
                a = acc[f"d{down}{b}"][key]; a[0] += conv; a[1] += 1

    # drives
    for d in load_gz(f"hist/drives{y}.json.gz"):
        if d["gameId"] not in done or d["driveResult"] in SKIP_DRIVES:
            continue
        if garbage(d.get("startPeriod"), (d.get("startOffenseScore") or 0) - (d.get("startDefenseScore") or 0)):
            continue
        key = (d["gameId"], d["offense"]); opp[key] = d["defense"]
        delta = (d.get("endOffenseScore") or 0) - (d.get("startOffenseScore") or 0)
        td = d["id"] in drive_td or d["driveResult"] == "TD"
        pts = (delta if 6 <= delta <= 8 else 7) if td else (3 if d["driveResult"] == "FG" else 0)
        a = acc["ppd"][key]; a[0] += pts; a[1] += 1
        if d.get("startYardsToGoal") is not None:
            a = acc["fp"][key]; a[0] += 100 - d["startYardsToGoal"]; a[1] += 1
        reach = drive_min.get(d["id"], d.get("startYardsToGoal") or 100)
        if reach <= 40:
            a = acc["p40"][key]; a[0] += pts; a[1] += 1
        if reach <= 20:
            kind = drive_td.get(d["id"]) if td else None
            for k, hit in (("rzTD", td), ("rzSc", pts > 0), ("rzRun", kind == "run"), ("rzPass", kind == "pass")):
                a = acc[k][key]; a[0] += hit; a[1] += 1

    # havoc (CFBD, from box scores): each team's offense row is havoc it suffered
    for h in json.load(open(f"hist/havoc{y}.json")):
        o = h.get("offense") or {}
        if h["gameId"] not in done or not o.get("totalPlays"):
            continue
        key = (h["gameId"], h["team"]); opp[key] = h["opponent"]
        for k, f in (("havoc", "havocRate"), ("havF7", "frontSevenHavocRate"), ("havDB", "dbHavocRate")):
            if o.get(f) is not None:
                acc[k][key] = [o[f] * o["totalPlays"], o["totalPlays"]]
    return acc, opp


def rank(vals, teams, high):
    have = [t for t in teams if vals.get(t) is not None]
    order = sorted(have, key=lambda t: vals[t], reverse=high)
    return {t: i + 1 for i, t in enumerate(order)}


def season(y):
    s = B.S[y]
    fbs = sorted(s.fbs)
    acc, opp = collect(y)
    ref = float(np.mean([r["offense"]["plays"] for r in s.a if r["offense"].get("plays")]))
    out = {t: {} for t in fbs}
    for k in KEYS:
        rows, ro, rd = [], collections.defaultdict(lambda: [0.0, 0.0]), collections.defaultdict(lambda: [0.0, 0.0])
        for (gid, t), (num, den) in acc[k].items():
            o = opp.get((gid, t))
            if not den or o is None:
                continue
            g = s.gm.get(gid); h = 0
            if g and not g["neutralSite"]: h = 1 if g["homeTeam"] == t else -1
            rows.append([t, o, h, num / den, den])
            ro[t][0] += num; ro[t][1] += den
            rd[o][0] += num; rd[o][1] += den
        if len(rows) < 50:
            continue
        mw = float(np.mean([r[4] for r in rows]))
        off, dfn = B.ridge_units([tuple(r[:4]) + (r[4] * ref / mw,) for r in rows], B.AU, s.fbs)
        raw_o = {t: a / b for t, (a, b) in ro.items() if b}
        raw_d = {t: a / b for t, (a, b) in rd.items() if b}
        avg_o = float(np.mean([raw_o[t] for t in fbs if t in raw_o]))
        avg_d = float(np.mean([raw_d[t] for t in fbs if t in raw_d]))
        mo = float(np.mean([off[t] for t in fbs if t in off]))
        md = float(np.mean([dfn[t] for t in fbs if t in dfn]))
        adj_o = {t: avg_o + off[t] - mo for t in fbs if t in off}
        adj_d = {t: avg_d + dfn[t] - md for t in fbs if t in dfn}
        hi = HIGH[k]
        rk = [rank(raw_o, fbs, hi), rank(adj_o, fbs, hi), rank(raw_d, fbs, not hi), rank(adj_d, fbs, not hi)]
        nd = 4 if k in ("sr", "stuff", "havoc", "havF7", "havDB") or k.startswith(("rz", "d3", "d4")) else 3
        rnd = lambda v: None if v is None else round(float(v), nd)
        for t in fbs:
            out[t][k] = [rnd(raw_o.get(t)), rnd(adj_o.get(t)), rnd(raw_d.get(t)), rnd(adj_d.get(t))] + [r.get(t) for r in rk]
    n_plays = sum(1 for _ in acc["xrun"])
    return out, {"teamGames": n_plays, "throughWeek": max(g["week"] for g in s.done)}


def write_teams(path, teams):
    with open(path, "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(t, separators=(",", ":")) for t in teams) + "\n]\n")


if __name__ == "__main__":
    info = {}
    for y in SEASONS:
        if not os.path.exists(f"hist/drives{y}.json.gz") or not glob.glob(f"hist/plays/{y}w*.json.gz"):
            raise SystemExit(f"team_adv: play-by-play data for {y} is missing; run fetch_cfbd.py --only pbp")
        stats, info[str(y)] = season(y)
        if y == CUR:
            d = json.load(open("out/uniq_cfb_2026.json")); teams = d["teams"]
        else:
            teams = json.load(open(f"site/seasons/{y}.json"))
        missing = [t["team"] for t in teams if t["team"] not in stats]
        for t in teams:
            t["adv"] = stats.get(t["team"], {})
        if y == CUR:
            d["meta"]["adv"] = {"defs": [list(x) for x in DEFS], "seasons": info}
            json.dump(d, open("out/uniq_cfb_2026.json", "w"), separators=(",", ":"))
        else:
            write_teams(f"site/seasons/{y}.json", teams)
        print(y, f"{len(stats)} FBS teams, {info[str(y)]['teamGames']} team-games", f"(no stats: {missing})" if missing else "")
