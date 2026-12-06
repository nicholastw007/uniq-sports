"""Checks for playoff_build.py on 2020-2025 against the real brackets. Run: python tests/test_playoff.py (after playoff_build.py)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playoff_build import is_live

# Official CFP seeds (in order) and national champions
REAL = {
    2020: (["Alabama", "Clemson", "Ohio State", "Notre Dame"], "Alabama"),
    2021: (["Alabama", "Michigan", "Georgia", "Cincinnati"], "Georgia"),
    2022: (["Georgia", "Michigan", "TCU", "Ohio State"], "Georgia"),
    2023: (["Michigan", "Washington", "Texas", "Alabama"], "Michigan"),
    2024: (["Oregon", "Georgia", "Boise State", "Arizona State", "Texas", "Penn State", "Notre Dame", "Ohio State",
            "Tennessee", "Indiana", "SMU", "Clemson"], "Ohio State"),
    2025: (["Indiana", "Ohio State", "Georgia", "Texas Tech", "Oregon", "Ole Miss", "Texas A&M", "Oklahoma",
            "Alabama", "Miami", "Tulane", "James Madison"], "Indiana"),
}

failures = []
def check(cond, msg):
    if not cond: failures.append(msg)

for y, (seeds, champ) in REAL.items():
    d = json.load(open(f"site/playoff/{y}.json"))
    check(d["status"] == "complete", f"{y}: status {d['status']}")
    check(d["seeds"] == seeds, f"{y}: seeds {d['seeds']} != {seeds}")
    check(d["champion"] == champ, f"{y}: champion {d['champion']} != {champ}")
    check(d["verified"], f"{y}: not checked against real games")
    slots = {s["id"]: s for s in d["slots"]}
    for s in d["slots"]:
        check(s["result"] is not None and s["gameId"], f"{y} {s['id']}: no real game/result")
        for side, src in zip(("a", "b"), s["from"]):              # winners advance into the slot they feed
            if src: check(s[side] == slots[src]["result"]["winner"], f"{y} {s['id']}: {s[side]} isn't the winner of {src}")
    teams = d["odds"]["teams"]
    for key in ("title", "titleStart"):
        tot = sum(t[key] for t in teams)
        check(abs(tot - 1) < 1e-3, f"{y}: {key} odds sum to {tot}")
    for r in range(len(d["rounds"])):                             # every round's games are won by someone
        games = sum(1 for s in d["slots"] if s["round"] == r)
        tot = sum((t["win"][r] or 0) for t in teams)
        check(abs(tot - games) < 1e-2, f"{y}: round {r} win chances sum to {tot}, expected {games}")
    check(next(t for t in teams if t["team"] == champ)["title"] == 1.0, f"{y}: champion's final title odds aren't 100%")

# A wrong seeding must be rejected: 8/9 swapped (same pairings, wrong host) and 4/5 swapped (different pairings)
import playoff_build as PB
fmt = json.load(open("formats/cfp12.json")); real = list(REAL[2025][0]); games = PB.playoff_games(2025)
for i, j in ((7, 8), (3, 4)):
    wrong = list(real); wrong[i], wrong[j] = wrong[j], wrong[i]
    try:
        PB.bracket(fmt, wrong, games); failures.append(f"2025 seeds with {real[i]}/{real[j]} swapped were accepted")
    except PB.Mismatch:
        pass

# Tab rule: shown from a seeded bracket until April 1 of the next year, never for a hidden season
d = json.load(open("site/playoff/2025.json"))
check(is_live(d, "2025-12-07"), "2025 bracket should show on Dec 7, 2025")
check(is_live(d, "2026-03-31"), "2025 bracket should still show on Mar 31, 2026")
check(not is_live(d, "2026-04-01"), "2025 bracket should hide on Apr 1, 2026")
check(not is_live({"status": "hidden", "showUntil": "2027-04-01"}, "2026-12-07"), "hidden season must not show")

print("\n".join(failures) if failures else f"all playoff checks passed for {', '.join(map(str, REAL))}")
sys.exit(1 if failures else 0)
