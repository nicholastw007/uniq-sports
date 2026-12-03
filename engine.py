"""UNIQ Power Rating engine v1 (college football).

Inputs (CFBD JSON exports): raw/games.json, raw/adv.json, raw/teams.json, raw/totals.json, raw/adv2025.json
Output: out/uniq_cfb_2026.json
"""
import json, math, sys
from collections import defaultdict
import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge

RAW = "raw"
games = json.load(open(f"{RAW}/games.json"))
adv = json.load(open(f"{RAW}/adv.json"))
teams = json.load(open(f"{RAW}/teams.json"))
totals = json.load(open(f"{RAW}/totals.json"))
adv25 = json.load(open(f"{RAW}/adv2025.json"))

FBS = {t["school"] for t in teams}
TEAM_INFO = {t["school"]: t for t in teams}
FCS = "FCS (all)"

def norm(name):
    return name if name in FBS else FCS

# game lookup: gameId -> (home, away, neutral, week)
GAME = {g["id"]: g for g in games}

def home_flag(gid, team):
    g = GAME.get(gid)
    if g is None or g["neutralSite"]:
        return 0
    return 1 if g["homeTeam"] == team else -1

# ---------- opponent-adjusted unit ratings (ridge) ----------
def adjust(rows, metric_fn, alpha, weight_key="plays"):
    """rows: list of (team, opp, home, value, weight). Model: value = mu + O[team] - D[opp] + h*home.
    Returns dict off, dict def (def positive = allows more), mu, h."""
    names = sorted({r[0] for r in rows} | {r[1] for r in rows})
    idx = {n: i for i, n in enumerate(names)}
    n = len(names)
    data, ri, ci = [], [], []
    y, w = [], []
    for k, (t, o, h, v, wt) in enumerate(rows):
        ri += [k, k, k]; ci += [idx[t], n + idx[o], 2 * n]; data += [1.0, 1.0, float(h)]
        y.append(v); w.append(wt)
    X = sparse.csr_matrix((data, (ri, ci)), shape=(len(rows), 2 * n + 1))
    m = Ridge(alpha=alpha, fit_intercept=True)
    m.fit(X, np.array(y), sample_weight=np.array(w))
    coef = m.coef_
    off = {nm: coef[idx[nm]] for nm in names}
    dfn = {nm: coef[n + idx[nm]] for nm in names}  # opponent effect on offense value (positive = bad defense)
    return off, dfn, m.intercept_, coef[2 * n]

def unit_rows(adv_rows, key_path, max_week=99):
    rows = []
    for r in adv_rows:
        if r["week"] > max_week:
            continue
        o = r["offense"]
        v = o
        for k in key_path:
            v = v.get(k) if isinstance(v, dict) else None
        if v is None or o.get("plays", 0) == 0:
            continue
        rows.append((norm(r["team"]), norm(r["opponent"]), home_flag(r["gameId"], r["team"]), float(v), float(o["plays"])))
    return rows

def margin_rows(max_week=99, cap=28):
    rows = []
    for g in games:
        if not g["completed"] or g["week"] > max_week or g["homePoints"] is None:
            continue
        m = g["homePoints"] - g["awayPoints"]
        m = max(-cap, min(cap, m))
        rows.append((norm(g["homeTeam"]), norm(g["awayTeam"]), 0 if g["neutralSite"] else 1, m))
    return rows

def margin_ratings(rows, alpha):
    names = sorted({r[0] for r in rows} | {r[1] for r in rows})
    idx = {n: i for i, n in enumerate(names)}
    n = len(names)
    data, ri, ci, y = [], [], [], []
    for k, (h, a, hf, m) in enumerate(rows):
        ri += [k, k, k]; ci += [idx[h], idx[a], n]; data += [1.0, -1.0, float(hf)]; y.append(m)
    X = sparse.csr_matrix((data, (ri, ci)), shape=(len(rows), n + 1))
    mdl = Ridge(alpha=alpha, fit_intercept=False).fit(X, np.array(y))
    r = {nm: mdl.coef_[idx[nm]] for nm in names}
    mean_fbs = np.mean([v for k, v in r.items() if k in FBS])
    return {k: v - mean_fbs for k, v in r.items()}, mdl.coef_[n]

def plays_per_game(adv_rows):
    p = [r["offense"]["plays"] for r in adv_rows if r["offense"].get("plays")]
    return float(np.mean(p))

def build(max_week=99, alpha_u=400.0, alpha_m=4.0, w_eff=0.7, adv_rows=None):
    adv_rows = adv_rows if adv_rows is not None else adv
    ppg = plays_per_game([r for r in adv_rows if r["week"] <= max_week])
    off, dfn, mu, h = adjust(unit_rows(adv_rows, ["ppa"], max_week), None, alpha_u)
    # points scale: per-play PPA effect * plays/game. Defense rating: positive = good (prevents points).
    fbs_names = [t for t in off if t in FBS]
    o_mean = np.mean([off[t] for t in fbs_names]); d_mean = np.mean([dfn[t] for t in fbs_names])
    off_pts = {t: (off[t] - o_mean) * ppg for t in off}
    def_pts = {t: -(dfn[t] - d_mean) * ppg for t in dfn}
    eff = {t: off_pts[t] + def_pts.get(t, 0) for t in off_pts}
    res = {"off_pts": off_pts, "def_pts": def_pts, "eff": eff, "ppg": ppg, "h_ppa": h}
    if adv_rows is adv:
        mr, hfa = margin_ratings(margin_rows(max_week), alpha_m)
        res["margin"] = mr; res["hfa"] = hfa
        res["power"] = {t: w_eff * eff.get(t, 0) + (1 - w_eff) * mr.get(t, 0) for t in set(eff) | set(mr)}
    return res

# ---------- backtest: fit through week 9, predict weeks 10-13 ----------
def backtest(alpha_u, alpha_m, w_eff, train_to=9):
    R = build(train_to, alpha_u, alpha_m, w_eff)
    p, hfa = R["power"], R["hfa"]
    errs, right, n = [], 0, 0
    for g in games:
        if not g["completed"] or g["week"] <= train_to or g["week"] > 13:
            continue
        hm, aw = norm(g["homeTeam"]), norm(g["awayTeam"])
        if hm not in p or aw not in p:
            continue
        pred = p[hm] - p[aw] + (0 if g["neutralSite"] else hfa)
        act = g["homePoints"] - g["awayPoints"]
        errs.append(act - pred); n += 1
        right += (pred > 0) == (act > 0)
    e = np.array(errs)
    return {"games": n, "mae": float(np.mean(np.abs(e))), "rmse": float(np.sqrt(np.mean(e ** 2))),
            "winner_pct": right / n, "resid_sd": float(np.std(e))}

if __name__ == "__main__" and "tune" in sys.argv:
    best = None
    for au in [100, 250, 400, 800, 1500]:
        for am in [2, 4, 8, 16]:
            for w in [0.0, 0.3, 0.5, 0.7, 0.85, 1.0]:
                b = backtest(au, am, w)
                if best is None or b["mae"] < best[0]["mae"]:
                    best = (b, au, am, w)
    print("best", best)
    for w in [0.0, 0.5, 0.7, 1.0]:
        print("w", w, backtest(best[1], best[2], w))
    sys.exit()
