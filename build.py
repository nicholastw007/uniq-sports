import json, math
from collections import defaultdict
import numpy as np
import engine as E

import backtest as B
_N = {int(k): v for k, v in json.load(open("out/prior_v2.json")).items()}
for _y in _N: B.PRIOR[_y] = {**B.PRIOR[_y], **{k: v for k, v in _N[_y].items() if k != B.FCS}}
BT = json.load(open("out/backtest_results.json"))
BP = BT["params"]
AU, AM, W_EFF, W_PRIOR, SD = 50.0, 1.0, BP["w"], None, BT["sd"]
rng = np.random.default_rng(2026)

def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))

def wp(spread):  # P(win) for a team favored by `spread`
    return phi(spread / SD)

P25 = E.build(99, AU, AM, 1.0, adv_rows=E.adv25)["eff"]
m25 = np.mean([v for k, v in P25.items() if k in E.FBS])
P25 = {k: v - m25 for k, v in P25.items()}

def power_at(max_week):
    R = E.build(max_week, AU, AM, W_EFF)
    p, hfa = B.ratings(2026, max_week, BP)
    p = {(E.FCS if k == B.FCS else k): v for k, v in p.items()}
    mean = np.mean([v for k, v in p.items() if k in E.FBS])
    R["hfa"] = hfa
    return {k: v - mean for k, v in p.items()}, R

POWER, R = power_at(99)
HFA = R["hfa"]
FBS = sorted(E.FBS)

# extra adjusted metrics
def adj_metric(path):
    off, dfn, mu, h = E.adjust(E.unit_rows(E.adv, path), None, AU)
    return off, dfn, mu

def raw_metric(path, side):
    tot, w = defaultdict(float), defaultdict(float)
    for r in E.adv:
        o = r[side]; v = o
        for k in path:
            v = v.get(k) if isinstance(v, dict) else None
        if v is None or not o.get("plays"):
            continue
        tot[r["team"]] += v * o["plays"]; w[r["team"]] += o["plays"]
    return {t: tot[t] / w[t] for t in w}

metrics = {}
for key, path in {"ppa": ["ppa"], "sr": ["successRate"], "xpl": ["explosiveness"],
                  "rush": ["rushingPlays", "ppa"], "pass": ["passingPlays", "ppa"]}.items():
    off, dfn, mu = adj_metric(path)
    ro, rd = raw_metric(path, "offense"), raw_metric(path, "defense")
    o_m = np.mean([off[t] for t in FBS]); d_m = np.mean([dfn[t] for t in FBS])
    raw_avg_o = np.mean([ro[t] for t in FBS]); raw_avg_d = np.mean([rd[t] for t in FBS])
    metrics[key] = {
        "off_raw": ro, "def_raw": rd,
        # adjusted value expressed on the raw scale: league average + team effect
        "off_adj": {t: raw_avg_o + (off[t] - o_m) for t in FBS},
        "def_adj": {t: raw_avg_d + (dfn[t] - d_m) for t in FBS},
    }

def rank(d, high_good=True):
    order = sorted(FBS, key=lambda t: d[t], reverse=high_good)
    return {t: i + 1 for i, t in enumerate(order)}

# totals
TOT = defaultdict(dict)
for x in E.totals:
    TOT[x["team"]][x["statName"]] = x["statValue"]

# games / records
completed = [g for g in E.games if g["completed"] and g["homePoints"] is not None]
upcoming = [g for g in E.games if not g["completed"]]
rec = {t: [0, 0] for t in FBS}
log = defaultdict(list)
advmap = {(r["gameId"], r["team"]): r for r in E.adv}
for g in sorted(completed, key=lambda g: g["startDate"]):
    for side, opp in (("home", "away"), ("away", "home")):
        t = g[f"{side}Team"]
        if t not in E.FBS:
            continue
        o = g[f"{opp}Team"]; pf, pa = g[f"{side}Points"], g[f"{opp}Points"]
        rec[t][0 if pf > pa else 1] += 1
        loc = "N" if g["neutralSite"] else ("H" if side == "home" else "A")
        a = advmap.get((g["id"], t))
        log[t].append({"wk": g["week"], "opp": o, "loc": loc, "pf": pf, "pa": pa,
                       "oppR": round(POWER.get(E.norm(o), 0), 1),
                       "offPPA": round(a["offense"]["ppa"], 3) if a and a["offense"].get("ppa") is not None else None,
                       "defPPA": round(a["defense"]["ppa"], 3) if a and a["defense"].get("ppa") is not None else None})

# SOS and résumé (strength of record vs a #25 team)
ranked_power = sorted(FBS, key=lambda t: POWER[t], reverse=True)
R25 = POWER[ranked_power[24]]
def loc_adj(loc):
    return HFA if loc == "H" else (-HFA if loc == "A" else 0)
SOS, RES, EXPW = {}, {}, {}
for t in FBS:
    opps = [POWER.get(E.norm(x["opp"]), 0) for x in log[t]]
    SOS[t] = float(np.mean(opps)) if opps else 0.0
    exp = sum(wp(R25 - POWER.get(E.norm(x["opp"]), 0) + loc_adj(x["loc"])) for x in log[t])
    EXPW[t] = exp
    RES[t] = rec[t][0] - exp

# upcoming games: predictions
preds = []
for g in sorted(upcoming, key=lambda g: g["startDate"]):
    h, a = g["homeTeam"], g["awayTeam"]
    sp = POWER.get(E.norm(h), 0) - POWER.get(E.norm(a), 0) + (0 if g["neutralSite"] else HFA)
    preds.append({"wk": g["week"], "date": g["startDate"][:10], "home": h, "away": a, "neutral": g["neutralSite"],
                  "notes": g.get("notes") or "", "spread": round(sp, 1), "homeWin": round(wp(sp), 3),
                  "projHome": None, "projAway": None})

# projected résumé ranking after remaining games (10,000 sims)
N = 10000
proj_rank_samples = defaultdict(list)
fbs_idx = {t: i for i, t in enumerate(FBS)}
base_w = np.array([rec[t][0] for t in FBS], float)
base_exp = np.array([EXPW[t] for t in FBS])
sim_w = np.tile(base_w, (N, 1)); sim_exp = np.tile(base_exp, (N, 1))
for p in preds:
    hw = rng.random(N) < p["homeWin"]
    for team, won, loc in ((p["home"], hw, "N" if p["neutral"] else "H"), (p["away"], ~hw, "N" if p["neutral"] else "A")):
        if team not in fbs_idx:
            continue
        opp = p["away"] if team == p["home"] else p["home"]
        i = fbs_idx[team]
        sim_w[:, i] += won
        sim_exp[:, i] += wp(R25 - POWER.get(E.norm(opp), 0) + loc_adj(loc))
score = sim_w - sim_exp
ranks = (-score).argsort(axis=1).argsort(axis=1) + 1
PROJ = {t: {"med": int(np.median(ranks[:, i])), "lo": int(np.percentile(ranks[:, i], 10)),
            "hi": int(np.percentile(ranks[:, i], 90))} for t, i in fbs_idx.items()}

# rating history by week
hist = defaultdict(list)
for wk in range(3, 14):
    p, _ = power_at(wk)
    order = sorted(FBS, key=lambda t: p[t], reverse=True)
    rk = {t: i + 1 for i, t in enumerate(order)}
    for t in FBS:
        hist[t].append([wk, round(p[t], 1), rk[t]])

r_power = rank(POWER); r_off = rank(R["off_pts"]); r_def = rank(R["def_pts"]); r_res = rank(RES); r_sos = rank(SOS)
r_raw_off = rank(metrics["ppa"]["off_raw"]); r_raw_def = rank(metrics["ppa"]["def_raw"], high_good=False)

def g(t, k, d=0):
    return TOT[t].get(k, d)

out_teams = []
for t in FBS:
    info = E.TEAM_INFO[t]; games_n = max(1, g(t, "games", 1))
    met = {}
    for key, m in metrics.items():
        met[key] = {"offRaw": round(m["off_raw"][t], 3), "offAdj": round(m["off_adj"][t], 3),
                    "defRaw": round(m["def_raw"][t], 3), "defAdj": round(m["def_adj"][t], 3),
                    "offRawRk": rank(m["off_raw"])[t], "offAdjRk": rank(m["off_adj"])[t],
                    "defRawRk": rank(m["def_raw"], False)[t], "defAdjRk": rank(m["def_adj"], False)[t]}
    out_teams.append({
        "team": t, "abbr": info.get("abbreviation") or t[:4].upper(), "mascot": info.get("mascot"),
        "conf": info.get("conference"), "color": info.get("color") or "#666666", "alt": info.get("alternateColor") or "#ffffff",
        "w": rec[t][0], "l": rec[t][1],
        "power": round(POWER[t], 1), "powerRk": r_power[t],
        "off": round(R["off_pts"][t], 1), "offRk": r_off[t], "def": round(R["def_pts"][t], 1), "defRk": r_def[t],
        "offRawRk": r_raw_off[t], "defRawRk": r_raw_def[t],
        "sos": round(SOS[t], 1), "sosRk": r_sos[t],
        "resume": round(RES[t], 2), "resumeRk": r_res[t],
        "proj": PROJ[t], "prior2025": round(P25.get(t, 0), 1),
        "metrics": met,
        "season": {"ypg": round(g(t, "totalYards") / games_n, 1), "oppYpg": round(g(t, "totalYardsOpponent") / games_n, 1),
                   "toMargin": g(t, "turnoversOpponent") - g(t, "turnovers"),
                   "third": round(100 * g(t, "thirdDownConversions") / max(1, g(t, "thirdDowns")), 1),
                   "thirdOpp": round(100 * g(t, "thirdDownConversionsOpponent") / max(1, g(t, "thirdDownsOpponent")), 1),
                   "sacks": g(t, "sacks"), "tfl": g(t, "tacklesForLoss"), "pens": round(g(t, "penaltyYards") / games_n, 1)},
        "log": log[t], "hist": hist[t],
    })

# backtest summary for the methodology page
bt_err, bt_right, bt_n = [], 0, 0
p9, R9 = power_at(9)
for gm in completed:
    if 10 <= gm["week"] <= 13:
        h, a = E.norm(gm["homeTeam"]), E.norm(gm["awayTeam"])
        pr = p9[h] - p9[a] + (0 if gm["neutralSite"] else R9["hfa"])
        act = gm["homePoints"] - gm["awayPoints"]
        bt_err.append(abs(act - pr)); bt_right += (pr > 0) == (act > 0); bt_n += 1

from datetime import datetime
from zoneinfo import ZoneInfo
meta = {"season": 2026, "throughWeek": max(gm["week"] for gm in completed),
        "generated": datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d"),
        "hfa": round(HFA, 1), "sd": SD, "playsPerGame": round(R["ppg"], 1), "fcsRating": round(POWER.get(E.FCS, 0), 1),
        "backtest": {"games": bt_n, "mae": round(float(np.mean(bt_err)), 1), "winnerPct": round(100 * bt_right / bt_n, 1)},
        "multi": BT["results"], "priorC": BP["c"],
        "weights": {"efficiency": W_EFF, "margin": round(1 - W_EFF, 2), "prior2025": round(BP["c"] / (BP["c"] + 12), 2)}, "prior2026": {t: round(v, 1) for t, v in B.PRIOR[2026].items() if t in E.FBS}}
import os
os.makedirs("out", exist_ok=True)
json.dump({"meta": meta, "teams": out_teams, "upcoming": preds}, open("out/uniq_cfb_2026.json", "w"), separators=(",", ":"))
top = sorted(out_teams, key=lambda x: x["powerRk"])[:25]
for x in top:
    print(f'{x["powerRk"]:>2} {x["team"]:<20} {x["w"]}-{x["l"]}  PWR {x["power"]:>5}  O {x["off"]:>5}({x["offRk"]})  D {x["def"]:>5}({x["defRk"]})  SOS#{x["sosRk"]:<3} RES#{x["resumeRk"]:<3} proj {x["proj"]}')
print(meta)
for p in preds:
    print(p["wk"], p["away"], "@", p["home"], "N" if p["neutral"] else "", p["spread"], p["homeWin"], p["notes"])
