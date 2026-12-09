"""Bowl games outside the playoff on Matchups: UNIQ vs Vegas lines, bowl name and date, sorted by date, plus opt-out notes.

Reads hist/games{Y}_post.json and hist/lines{Y}_post.json for the current season and adds every bowl that isn't a
College Football Playoff game (those are on the Playoff page) and hasn't been played to out/uniq_cfb_2026.json
"upcoming", after the regular-season games. Bowls are neutral-site unless the provider marks the game as played in
the home team's stadium (e.g. a team hosting its own bowl), which gets UNIQ's usual home-field points.

Opt-outs: overrides/optouts{Y}.json, a list of {"team": ..., "player": ..., "position": ...} you can edit on GitHub.
Matching players are shown as a note on that team's game card (bowls and other upcoming games). A team name that
doesn't match any FBS team is reported in the log and skipped; an unreadable file is reported and ignored, so a typo
never stops the daily update. Run after build.py and qb_watch.py (it re-adds bowls each run, so it's safe to re-run).
"""
import json, os
from scipy.special import ndtr
from playoff_build import PLAYOFF_NOTE, load_rows, market

CUR = 2026


def load_optouts(y, teams):
    path = f"overrides/optouts{y}.json"
    if not os.path.exists(path):
        return {}
    try:
        raw = json.load(open(path))
    except ValueError as e:
        print(f"WARNING: {path} isn't valid JSON ({e}); opt-outs ignored this run")
        return {}
    rows = raw.get("optouts", []) if isinstance(raw, dict) else raw
    out = {}
    for r in rows:
        if not isinstance(r, dict) or not r.get("team") or not r.get("player"):
            print(f"WARNING: {path}: skipped entry without a team and player: {r}")
            continue
        if r["team"] not in teams:
            print(f"WARNING: {path}: team '{r['team']}' doesn't match any FBS team name on the site; skipped ({r['player']})")
            continue
        out.setdefault(r["team"], []).append({"team": r["team"], "player": str(r["player"]).strip(),
                                              "position": str(r.get("position") or "").strip()})
    return out


def main():
    d = json.load(open("out/uniq_cfb_2026.json"))
    power = {t["team"]: t["power"] for t in d["teams"]}
    hfa, sd = d["meta"]["hfa"], d["meta"]["sd"]
    optouts = load_optouts(CUR, power)
    lines = load_rows(f"hist/lines{CUR}_post.json")
    bowls, skipped = [], []
    for g in load_rows(f"hist/games{CUR}_post.json"):
        notes = g.get("notes") or ""
        if any(k in notes.lower() for k in PLAYOFF_NOTE) or g.get("completed"):
            continue
        h, a = g.get("homeTeam"), g.get("awayTeam")
        if h not in power or a not in power:
            skipped.append(f"{notes or g.get('id')}: {a} vs {h}")
            continue
        neutral = bool(g.get("neutralSite", True))
        sp = power[h] - power[a] + (0 if neutral else hfa)
        b = {"wk": g.get("week"), "date": (g.get("startDate") or "")[:10], "start": g.get("startDate"), "home": h, "away": a,
             "neutral": neutral, "notes": notes or "Bowl game", "venue": g.get("venue"), "bowl": True,
             "spread": round(sp, 1), "homeWin": round(float(ndtr(sp / sd)), 3), "projHome": None, "projAway": None}
        b.update(market(lines, g["id"]))
        if "mkt" in b:
            b["edge"] = round(b["spread"] - b["mkt"], 1)
        bowls.append(b)
    bowls.sort(key=lambda b: (b["start"] or "", b["notes"]))
    regular = [u for u in d["upcoming"] if not u.get("bowl")]       # drop bowls added by an earlier run
    for u in regular + bowls:
        u["optouts"] = [o for t in (u["away"], u["home"]) for o in optouts.get(t, [])]
    d["upcoming"] = regular + bowls
    json.dump(d, open("out/uniq_cfb_2026.json", "w"), separators=(",", ":"))
    n_opt = sum(len(v) for v in optouts.values())
    print(f"{len(bowls)} bowl games added to Matchups ({sum('mkt' in b for b in bowls)} with a Vegas line, "
          f"{sum(not b['neutral'] for b in bowls)} in a team's home stadium); {n_opt} opt-outs"
          + (f"; skipped (team not rated): {'; '.join(skipped)}" if skipped else ""))


if __name__ == "__main__":
    main()
