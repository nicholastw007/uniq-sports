"""UNIQ multi-season, week-by-week backtest (2020-2025).
For every week, ratings are fit only on games before that week, then used to predict that week.
"""
import json, math, sys, itertools
from collections import defaultdict
import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge

H = "hist"
SEASONS = [2020, 2021, 2022, 2023, 2024, 2025]
AU, AM = 50.0, 1.0
P_ADJ2020 = False
INDIV_FCS = True   # v2: rate each FCS team individually (group effect + own deviation)  # tested Dec 2026: special 2020 handling did not improve predictions
FCS = "FCS"

def load(y):
    g = json.load(open(f"{H}/games{y}.json"))
    a = json.load(open(f"{H}/adv{y}.json"))
    fbs = {x["homeTeam"] for x in g if x["homeClassification"] == "fbs"} | {x["awayTeam"] for x in g if x["awayClassification"] == "fbs"}
    return g, a, fbs

def ridge_units(rows, alpha, fbs=None):
    names = sorted({r[0] for r in rows} | {r[1] for r in rows}); idx = {n: i for i, n in enumerate(names)}; n = len(names)
    ri, ci, dv, y, w = [], [], [], [], []
    G = 3 if fbs is not None else 0
    for k, (t, o, h, v, wt) in enumerate(rows):
        ri += [k, k, k]; ci += [idx[t], n + idx[o], 2 * n]; dv += [1.0, 1.0, float(h)]; y.append(v); w.append(wt)
        if fbs is not None:
            if t not in fbs: ri.append(k); ci.append(2 * n + 1); dv.append(1.0)
            if o not in fbs: ri.append(k); ci.append(2 * n + 2); dv.append(1.0)
    X = sparse.csr_matrix((dv, (ri, ci)), shape=(len(rows), 2 * n + G if G else 2 * n + 1))
    m = Ridge(alpha=alpha).fit(X, np.array(y), sample_weight=np.array(w))
    go = m.coef_[2 * n + 1] if fbs is not None else 0.0; gd = m.coef_[2 * n + 2] if fbs is not None else 0.0
    off = {nm: m.coef_[idx[nm]] + (go if fbs is not None and nm not in fbs else 0) for nm in names}
    dfn = {nm: m.coef_[n + idx[nm]] + (gd if fbs is not None and nm not in fbs else 0) for nm in names}
    return off, dfn

def ridge_margin(rows, alpha, fbs=None):
    names = sorted({r[0] for r in rows} | {r[1] for r in rows}); idx = {n: i for i, n in enumerate(names)}; n = len(names)
    ri, ci, dv, y = [], [], [], []
    for k, (h, a, hf, m) in enumerate(rows):
        ri += [k, k, k]; ci += [idx[h], idx[a], n]; dv += [1.0, -1.0, float(hf)]; y.append(m)
        if fbs is not None:
            d = (0 if h in fbs else 1) - (0 if a in fbs else 1)
            if d: ri.append(k); ci.append(n + 1); dv.append(float(d))
    X = sparse.csr_matrix((dv, (ri, ci)), shape=(len(rows), n + (2 if fbs is not None else 1)))
    m = Ridge(alpha=alpha, fit_intercept=False).fit(X, np.array(y))
    g = m.coef_[n + 1] if fbs is not None else 0.0
    return {nm: m.coef_[idx[nm]] + (g if fbs is not None and nm not in fbs else 0) for nm in names}, m.coef_[n]

class Season:
    def __init__(self, y):
        self.y = y
        self.g, self.a, self.fbs = load(y)
        self.gm = {x["id"]: x for x in self.g}
        self.norm = (lambda t: t) if INDIV_FCS else (lambda t: t if t in self.fbs else FCS)
        self.done = [x for x in self.g if x["completed"] and x["homePoints"] is not None]
        self.weeks = sorted({x["week"] for x in self.done})

    def eff(self, through, alpha):
        rows, plays = [], []
        for r in self.a:
            if r["week"] > through: continue
            t, o = self.norm(r["team"]), self.norm(r["opponent"])
            if (t not in self.fbs) and (o not in self.fbs) and not INDIV_FCS: continue
            off = r["offense"]
            if not off.get("plays") or off.get("ppa") is None: continue
            g = self.gm.get(r["gameId"]); h = 0
            if g and not g["neutralSite"]: h = 1 if g["homeTeam"] == r["team"] else -1
            rows.append((t, o, h, off["ppa"], off["plays"])); plays.append(off["plays"])
        if len(rows) < 40: return None
        off, dfn = ridge_units(rows, alpha, self.fbs if INDIV_FCS else None)
        ppg = float(np.mean(plays))
        fb = [t for t in off if t in self.fbs]
        om, dm = np.mean([off[t] for t in fb]), np.mean([dfn[t] for t in fb])
        return {t: (off[t] - om) * ppg - (dfn[t] - dm) * ppg for t in off}

    def margin(self, through, alpha):
        rows = []
        for g in self.done:
            if g["week"] > through: continue
            h, a = self.norm(g["homeTeam"]), self.norm(g["awayTeam"])
            m = max(-28, min(28, g["homePoints"] - g["awayPoints"]))
            rows.append((h, a, 0 if g["neutralSite"] else 1, m))
        if len(rows) < 30: return None, None
        r, hfa = ridge_margin(rows, alpha, self.fbs if INDIV_FCS else None)
        mean = np.mean([v for k, v in r.items() if k in self.fbs])
        return {k: v - mean for k, v in r.items()}, hfa

    def games_played(self, through):
        n = defaultdict(int)
        for g in self.done:
            if g["week"] <= through:
                n[g["homeTeam"]] += 1; n[g["awayTeam"]] += 1
        return n

S = {y: Season(y) for y in SEASONS + [2026]}
# priors: full-season efficiency rating of the previous year (2019 adv only needs units)
def prior_from_adv(y):
    a = json.load(open(f"{H}/adv{y}.json"))
    # FBS set: teams appearing in next year's or same year's games where available
    ss = S.get(y)
    fbs = ss.fbs if ss else S[y + 1].fbs
    class P: pass
    p = Season.__new__(Season); p.a = a; p.fbs = fbs; p.gm = ss.gm if ss else {}; p.norm = (lambda t: t) if INDIV_FCS else (lambda t: t if t in fbs else FCS)
    e = p.eff(99, AU)
    m = np.mean([v for k, v in e.items() if k in fbs])
    return {k: v - m for k, v in e.items()}
PRIOR = {y: prior_from_adv(y - 1) for y in SEASONS + [2026]}

# cache fits per season/week (independent of blend params)
CACHE = {}
def fits(y, through):
    key = (y, through)
    if key not in CACHE:
        s = S[y]; k = 2.0 if (y == 2020 and P_ADJ2020) else 1.0   # optional extra shrinkage in 2020
        e = s.eff(through, AU * k)
        mr, hfa = s.margin(through, AM * k)
        CACHE[key] = (e, mr, hfa, s.games_played(through))
    return CACHE[key]

def ratings(y, through, P):
    e, mr, hfa_est, gp = fits(y, through)
    s = S[y]; prior = PRIOR[y]
    shrink = P["s"] * (P["f2020"] if y == 2021 else 1.0)
    nonfbs_prior = [v for k, v in prior.items() if k not in s.fbs and k != FCS]
    fcs_prior = float(np.mean(nonfbs_prior)) if nonfbs_prior else prior.get(FCS, -25.0)
    teams = set(s.fbs) | {FCS}
    if INDIV_FCS:
        teams |= {t for g in s.done for t in (g["homeTeam"], g["awayTeam"])}
        if e: teams |= set(e)
    out = {}
    for t in teams:
        if t in s.fbs:
            pr = shrink * prior.get(t, P["newteam"])
        else:
            pr = prior.get(t, fcs_prior) if (INDIV_FCS and t != FCS) else (e or {}).get(FCS, fcs_prior)
        if e is None or (t not in e and t != FCS):
            cur = None
        else:
            et = e.get(t, pr)
            cur = P["w"] * et + (1 - P["w"]) * (mr.get(t, et) if mr else et)
        n = gp.get(t, 0) if t != FCS else 99
        if INDIV_FCS and t not in s.fbs and t != FCS and e is not None and t in e:
            n = max(n, 3)
        pw = P["c"] / (P["c"] + n)
        out[t] = pr if cur is None else pw * pr + (1 - pw) * cur
    fv = [v for k, v in out.items() if k not in s.fbs and k != FCS]
    out[FCS] = float(np.mean(fv)) if fv else out.get(FCS, -25.0)
    if y == 2020 and P_ADJ2020:
        nd = sum(1 for g in s.done if g["week"] <= through)
        hfa = ((hfa_est or 0) * nd + 1.0 * 150) / (nd + 150)
    else:
        hfa = P["hfa"]
    return out, hfa

def run(P, seasons, sd=16.0):
    rec = []
    for y in seasons:
        s = S[y]
        for wk in s.weeks:
            r, hfa = ratings(y, wk - 1, P)
            for g in s.done:
                if g["week"] != wk: continue
                h, a = s.norm(g["homeTeam"]), s.norm(g["awayTeam"])
                if h not in s.fbs and a not in s.fbs: continue
                sp = r.get(h, r[FCS]) - r.get(a, r[FCS]) + (0 if g["neutralSite"] else hfa)
                act = g["homePoints"] - g["awayPoints"]
                if act == 0: continue
                p = 0.5 * (1 + math.erf(sp / sd / math.sqrt(2)))
                he, ae = g.get("homePregameElo"), g.get("awayPregameElo")
                pe = 1 / (1 + 10 ** (-(he - ae) / 400)) if he is not None and ae is not None else None
                rec.append((y, wk, sp, act, p, pe, (h not in s.fbs) or (a not in s.fbs), g["id"]))
    return rec

def summarize(rec, label=""):
    if not rec: return {}
    sp = np.array([r[2] for r in rec]); act = np.array([r[3] for r in rec]); p = np.array([r[4] for r in rec])
    win = (act > 0).astype(float)
    out = {"label": label, "games": len(rec), "winner_pct": round(100 * float(np.mean((sp > 0) == (act > 0))), 1),
           "mae": round(float(np.mean(np.abs(act - sp))), 2), "brier": round(float(np.mean((p - win) ** 2)), 4)}
    e = [(r[5], r[3] > 0) for r in rec if r[5] is not None]
    if e:
        pe = np.array([x[0] for x in e]); we = np.array([x[1] for x in e], float)
        pu = np.array([r[4] for r in rec if r[5] is not None])
        out["elo_games"] = len(e)
        out["elo_winner_pct"] = round(100 * float(np.mean((pe > .5) == (we > .5))), 1)
        out["uniq_winner_pct_same"] = round(100 * float(np.mean((pu > .5) == (we > .5))), 1)
        out["elo_brier"] = round(float(np.mean((pe - we) ** 2)), 4)
        out["uniq_brier_same"] = round(float(np.mean((pu - we) ** 2)), 4)
    return out

BASE = {"w": 0.7, "c": 4.0, "s": 0.8, "hfa": 3.0, "f2020": 0.75, "newteam": -10.0}

if __name__ == "__main__":
    train = [2021, 2022, 2023, 2024]
    best = None
    for w, c, s_, hfa in itertools.product([0.5, 0.7, 0.85, 1.0], [2, 4, 6, 10], [0.6, 0.8, 1.0], [2.5, 3.0, 3.5]):
        P = dict(BASE, w=w, c=c, s=s_, hfa=hfa)
        m = summarize(run(P, train))["mae"]
        if best is None or m < best[0]: best = (m, P)
    P = best[1]
    for f in [0.5, 0.75, 1.0]:
        print("f2020", f, summarize(run(dict(P, f2020=f), [2021]))["mae"])
    print("BEST", best)
    json.dump(P, open("out/backtest_params.json", "w"))
