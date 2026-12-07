"""Step 4 of docs/playoff-architecture.md: a made-up 24-team field through formats/cfp24.json, so 2027 needs no new code.

The field is the final 2026 committee top 24, seeded in ranking order, with 2026 UNIQ ratings. Checks the bracket
structure, byes, campus hosts, winners advancing through every round (with synthetic results), title odds and the
validation that rejects a wrong bracket. Run: python tests/test_playoff24.py (needs the 2026 data from update.py).
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import playoff_build as PB

failures = []
def check(cond, msg):
    if not cond: failures.append(msg)

fmt = json.load(open("formats/cfp24.json"))
rows = PB.load_rows("players_raw/Rankings2026.txt")
week = max((w for w in rows if w["seasonType"] == "regular" and any(p["poll"] == "Playoff Committee Rankings" for p in w["polls"])), key=lambda w: w["week"])
seeds = [r["school"] for r in sorted(next(p for p in week["polls"] if p["poll"] == "Playoff Committee Rankings")["ranks"], key=lambda r: r["rank"])][:24]
d26 = json.load(open("out/uniq_cfb_2026.json")); power = {t["team"]: t["power"] for t in d26["teams"]}; hfa, sd = d26["meta"]["hfa"], d26["meta"]["sd"]
check(len(seeds) == 24 and all(t in power for t in seeds), f"made-up field isn't 24 rated teams: {seeds}")
seed_of = {t: i + 1 for i, t in enumerate(seeds)}

# Structure: 23 games over 5 rounds, seeds 9-24 play the first round, seeds 1-8 enter in the second, campus games early
games = {g["id"]: g for g in fmt["games"]}
check(len(games) == 23 and [sum(g["round"] == r for g in fmt["games"]) for r in range(5)] == [8, 8, 4, 2, 1], "round sizes aren't 8/8/4/2/1")
r1 = sorted(sorted([g["a"]["seed"], g["b"]["seed"]]) for g in fmt["games"] if g["round"] == 0)
check(r1 == [[9 + k, 24 - k] for k in range(8)], f"first round isn't 9-24, 10-23, ... 16-17: {r1}")
for g in fmt["games"]:
    if g["round"] == 1:
        bye, src = g["a"]["seed"], games[g["b"]["winner"]]
        check(sorted([src["a"]["seed"], src["b"]["seed"]]) == [17 - bye, 16 + bye], f"{g['id']}: seed {bye} doesn't meet the {17 - bye}/{16 + bye} winner")
    check(g["site"] == ("higher seed" if g["round"] <= 1 else "neutral"), f"{g['id']}: site {g['site']}")

def play(results_upto, upset=None):
    """Synthetic playoff games: the better seed wins (or the worse seed in game `upset`), hosted per the format."""
    out, winner = [], {}
    for g in sorted(fmt["games"], key=lambda g: g["round"]):
        if g["round"] >= results_upto: break
        a = seeds[g["a"]["seed"] - 1] if "seed" in g["a"] else winner[g["a"]["winner"]]
        b = seeds[g["b"]["seed"] - 1] if "seed" in g["b"] else winner[g["b"]["winner"]]
        fav, dog = (a, b) if seed_of[a] < seed_of[b] else (b, a)
        w = dog if g["id"] == upset else fav
        winner[g["id"]] = w
        home, away = (fav, dog) if g["site"] == "higher seed" else (a, b)
        out.append({"id": 9000 + len(out), "homeTeam": home, "awayTeam": away, "neutralSite": g["site"] == "neutral", "completed": True,
                    "notes": f"College Football Playoff {fmt['rounds'][g['round']]}", "startDate": "2027-12-19T20:00:00.000Z",
                    "homePoints": 30 if w == home else 20, "awayPoints": 20 if w == home else 30})
    return out, winner

rng = np.random.default_rng(2027)
for upto, upset, label in ((0, None, "bracket set"), (1, None, "after the first round"), (2, "R1-8", "after round 2, No. 17 upset No. 16"), (5, "QF-1", "complete, No. 8 path upset in a quarterfinal")):
    real, winner = play(upto, upset)
    slots = PB.bracket(fmt, seeds, real)
    for s in slots.values():                                        # every decided slot holds the right winners
        for side, src in zip((s["a"], s["b"]), s["from"]):
            if src and slots[src]["result"]:
                check(side == slots[src]["result"]["winner"], f"{label}: {s['id']} got {side}, expected winner of {src}")
        if s["round"] < upto:
            check(s["result"] and s["result"]["winner"] == winner[s["id"]], f"{label}: {s['id']} result missing or wrong")
        if s["a"] and s["b"]:
            c = PB.card(s, seed_of, power, hfa, sd, fmt["rounds"], [])
            if s["site"] == "higher seed":
                check(c["home"] == min((s["a"], s["b"]), key=seed_of.get) and not c["neutral"], f"{label}: {s['id']} not hosted by the better seed")
            else:
                check(c["neutral"], f"{label}: {s['id']} should be neutral")
    odds = PB.simulate(fmt, seeds, slots, power, hfa, sd, upto, rng)
    check(abs(odds[:, -1].sum() - 1) < 1e-9, f"{label}: title odds sum to {odds[:, -1].sum()}")
    for r in range(5):
        check(abs(odds[:, r].sum() - [8, 8, 4, 2, 1][r]) < 1e-9, f"{label}: round {r} wins sum to {odds[:, r].sum()}")
    check(all(odds[i, 0] == 0 for i in range(8)), f"{label}: a bye seed won a first-round game")
    if upto == 5:
        champ = slots["F"]["result"]["winner"]
        check(odds[seed_of[champ] - 1, -1] == 1.0, f"{label}: champion {champ} doesn't have 100% title odds")
        check(champ != seeds[0], f"{label}: No. 1 should have lost the upset quarterfinal")
    print(f"  {label}: ok, favorite {seeds[int(odds[:, -1].argmax())]} {odds[:, -1].max():.1%}")

# A wrong bracket is rejected: swap seeds 1 and 2 (different second-round opponents) once round 2 has been played
real, _ = play(2)
try:
    PB.bracket(fmt, [seeds[1], seeds[0]] + seeds[2:], real); failures.append("swapped seeds 1/2 were accepted")
except PB.Mismatch:
    pass

print("\n".join(failures) if failures else f"all 24-team checks passed (made-up field: 2026 committee top 24, {seeds[0]} to {seeds[-1]})")
sys.exit(1 if failures else 0)
