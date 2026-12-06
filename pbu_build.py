"""UNIQ pass breakups (PBU) from play-by-play, per player, for seasons from PBU_FROM (2026) on.

Earlier seasons' play-by-play rarely names the defender on a breakup (2024: 4% of box-score passes defended,
2025: 49% and absent in half the games), so they get no PBU stats. From 2026 the play text names him on ~99%.

Inputs: hist/plays/{Y}w*.json.gz, hist/defbox/{Y}w*.json.gz (defensive box scores), site/players/{Y}.json
Adds p["s"]["pbu"] to every player in site/players/{Y}.json who appears in a defensive box score:
  n     pass breakups: incompletions whose play text says "broken up by" this player (including plays logged as
        "Penalty" where the penalty was declined, so the incompletion stands; "NO PLAY" penalties don't count)
  stop  drive-stopping PBUs: on 3rd/4th down, and the offense ran no further play on that drive
  rz    red zone PBUs: snapped at or inside the opponent's 20
  epa   EPA prevented: expected points before the play minus after (minus the play's EPA), summed
  gp    games played: games with a defensive stat in the box score
  bp    ball production per game: (PBUs + interceptions) / games played
  bpA   bp adjusted for the offenses faced (ridge model of PBU+INT per game allowed, as in backtest.py)
Run after players_build.py and players_extra.py, which rewrite the players files.
"""
import collections, glob, gzip, json, os, re
import numpy as np
import backtest as B
from fetch_cfbd import PBU_FROM

SEASONS = [y for y in B.SEASONS + [2026] if y >= PBU_FROM]
SCRIMMAGE = {"Rush", "Rushing Touchdown", "Pass Reception", "Pass Incompletion", "Passing Touchdown", "Sack",
             "Pass Interception Return", "Interception", "Interception Return Touchdown",
             "Fumble Recovery (Own)", "Fumble Recovery (Opponent)", "Fumble Return Touchdown", "Safety"}
INTS = {"Pass Interception Return", "Interception", "Interception Return Touchdown"}
# defender name ends at the next clause: "... broken up by #22 J.Sharpe QB hurried by ...", ", ...", "for a 1ST down",
# a penalty ("Team Penalty, ..." or "PENALTY UGA Holding declined") or the end of a sentence ("#7 A.Barker. #1 T.King injured")
NAME = re.compile(r"broken up by (?:#\d+ )?([A-Z][\w.'\-]*(?: [A-Z][\w.'\-]*)*?)"
                  r"(?= for a | QB hurried| [A-Z][A-Za-z.&' ]+ Penalty| PENALTY\b|\.(?:\s|$)|,|$)")


def is_breakup(p):
    """An incompletion the play text credits to a defender, and that stands (not wiped out by an accepted penalty)."""
    text = p.get("playText") or ""
    if "broken up by" not in text:
        return False
    if p["playType"] == "Pass Incompletion":
        return "NO PLAY" not in text
    return p["playType"] == "Penalty" and "pass incomplete" in text and "declined" in text.lower() and "NO PLAY" not in text
SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def key(name):
    """First initial + last name, so "J.Sharpe", "#22 J.Sharpe" and "Jalen Sharpe Jr." all match."""
    w = name.replace(".", ". ").split()
    last = [x for x in w if x.lower().strip(".") not in SUFFIX] or w
    return (w[0][0].upper(), last[-1].lower().strip("."))


def load_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def season(y):
    s = B.S[y]
    done = {g["id"] for g in s.done}
    path = f"site/players/{y}.json"
    players = json.load(open(path))
    by_id = {p["id"]: p for p in players}
    roster = collections.defaultdict(list)                     # (team, key) -> player ids, season fallback
    for p in players:
        roster[(p["team"], key(p["name"]))].append(p["id"])

    # defensive box scores: games played, opponents faced, and per-game names for matching
    games = collections.defaultdict(set)                       # player id -> game ids
    box = collections.defaultdict(list)                        # (game, team, key) -> ids
    side = {}                                                  # (game, team) -> opponent
    for f in sorted(glob.glob(f"hist/defbox/{y}w*.json.gz")):
        for g in load_gz(f):
            if g["id"] not in done:
                continue
            teams = [t["team"] for t in g["teams"]]
            for t in g["teams"]:
                side[(g["id"], t["team"])] = next((o for o in teams if o != t["team"]), None)
                seen = set()
                for c in t["categories"]:
                    for ty in c["types"]:
                        for a in ty["athletes"]:
                            if a["id"] in seen or not a.get("name"):
                                continue
                            seen.add(a["id"]); games[a["id"]].add(g["id"])
                            box[(g["id"], t["team"], key(a["name"]))].append(a["id"])

    # plays: breakups, interceptions, last scrimmage play of each drive
    pbus, team_bp, last = [], collections.Counter(), {}
    for f in sorted(glob.glob(f"hist/plays/{y}w*.json.gz")):
        for p in load_gz(f):
            if p["gameId"] not in done or p["playType"] not in SCRIMMAGE:
                continue
            order = (p.get("playNumber") or 0, int(p["id"]))
            if p["driveId"] not in last or order > last[p["driveId"]][0]:
                last[p["driveId"]] = (order, p["id"])
            if p["playType"] in INTS:
                team_bp[(p["gameId"], p["defense"])] += 1
            text = p.get("playText") or ""
            if is_breakup(p):
                team_bp[(p["gameId"], p["defense"])] += 1
                m = NAME.search(text)
                if m:
                    pbus.append((p, key(m.group(1))))

    stat = collections.defaultdict(lambda: {"n": 0, "stop": 0, "rz": 0, "epa": 0.0})
    matched = unmatched = 0
    for p, k in pbus:
        ids = box.get((p["gameId"], p["defense"], k)) or roster.get((p["defense"], k)) or []
        ids = list(dict.fromkeys(ids))
        if len(ids) != 1:
            unmatched += 1
            continue
        matched += 1
        x = stat[ids[0]]
        x["n"] += 1
        if p.get("down") in (3, 4) and last.get(p["driveId"], (None, None))[1] == p["id"]:
            x["stop"] += 1
        if (p.get("yardsToGoal") or 100) <= 20:
            x["rz"] += 1
        if p.get("ppa") is not None:
            x["epa"] -= p["ppa"]

    # opponent adjustment: how much ball production (PBU + INT per game) each offense allows
    rows = []
    for (gid, d), o in side.items():
        if o is None:
            continue
        g = s.gm.get(gid); h = 0
        if g and not g["neutralSite"]: h = 1 if g["homeTeam"] == o else -1
        rows.append((o, d, h, float(team_bp.get((gid, d), 0)), 1.0))
    ref = float(np.mean([r["offense"]["plays"] for r in s.a if r["offense"].get("plays")]))
    off, _ = B.ridge_units([r[:4] + (ref,) for r in rows], B.AU, s.fbs)
    fbs = [t for t in s.fbs if t in off]
    raw_allowed = collections.defaultdict(list)
    for o, d, h, v, w in rows:
        raw_allowed[o].append(v)
    avg = float(np.mean([np.mean(raw_allowed[t]) for t in fbs]))
    mo = float(np.mean([off[t] for t in fbs]))
    allowed = {t: avg + off[t] - mo for t in off}             # expected PBU+INT per game this offense allows

    out = 0
    for p in players:
        gp = len(games.get(p["id"], ()))
        if not gp:
            p["s"].pop("pbu", None)
            continue
        x = stat.get(p["id"], {"n": 0, "stop": 0, "rz": 0, "epa": 0.0})
        ints = ((p["s"].get("int") or {}).get("INT") or 0)
        bp = (x["n"] + ints) / gp
        faced = [allowed[side[(gid, p["team"])]] for gid in games[p["id"]] if side.get((gid, p["team"])) in allowed]
        factor = avg / float(np.mean(faced)) if faced and np.mean(faced) > 0 else 1.0
        p["s"]["pbu"] = {"n": x["n"], "stop": x["stop"], "rz": x["rz"], "epa": round(x["epa"], 1), "gp": gp,
                         "bp": round(bp, 2), "bpA": round(bp * factor, 2)}
        out += 1
    with open(path, "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(p, separators=(",", ":")) for p in players) + "\n]\n")
    found = sum(1 for p, k in pbus)
    print(f"{y}: {len(pbus)} named breakups, {matched} matched to a player ({100 * matched / max(1, found):.1f}%), "
          f"{unmatched} unmatched; PBU stats for {out} players; offenses allow {avg:.2f} PBU+INT per game on average")
    return {"breakups": len(pbus), "matched": matched}


if __name__ == "__main__":
    for y in SEASONS:
        if not glob.glob(f"hist/defbox/{y}w*.json.gz"):
            raise SystemExit(f"pbu_build: defensive box scores for {y} are missing; run fetch_cfbd.py --only defbox")
        season(y)
