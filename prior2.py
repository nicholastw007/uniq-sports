"""UNIQ preseason prior v2: last season's rating + returning production + roster talent + transfer portal.
Fits how each input predicts a team's full-season rating, then feeds that prior into the week-by-week backtest.
"""
import json, os, math, itertools
import numpy as np
import backtest as B

def load(name, y):
    p = f"pre/{name}{y}.json"
    return json.load(open(p)) if os.path.exists(p) else None

STAR_VAL = {1: 0.75, 2: 0.79, 3: 0.84, 4: 0.90, 5: 0.97}
def player_val(x):
    v = x.get("rating") or STAR_VAL.get(x.get("stars") or 0, 0.80)
    w = 2.0 if x.get("position") == "QB" else 1.0
    return w * max(0.0, v - 0.78)

def features(y):
    fbs = B.S[y].fbs
    prior = B.PRIOR[y]
    tal = {x["team"]: x["talent"] for x in (load("Talent", y) or [])}
    tv = [tal[t] for t in fbs if t in tal and tal[t] > 0]
    tm, ts = float(np.mean(tv)), float(np.std(tv))
    ret_raw = load("Returning", y)
    ret = {x["team"]: x for x in ret_raw} if ret_raw else None
    tr_raw = load("Transfer", y)
    net = None
    if tr_raw:
        net = {t: 0.0 for t in fbs}
        for x in tr_raw:
            if x.get("eligibility") == "Withdrawn": continue
            v = player_val(x)
            if x.get("destination") in net: net[x["destination"]] += v
            if x.get("origin") in net: net[x["origin"]] -= v
    F = {}
    for t in fbs:
        p = prior.get(t, -10.0)
        talz = (tal[t] - tm) / ts if t in tal and tal[t] > 0 else 0.0   # service academies report 0
        r = None
        if ret is not None:
            r = ret.get(t, {}).get("percentPPA")
            r = 0.6 if r is None else float(np.clip(r, 0.0, 1.2))
        n = net.get(t, 0.0) if net is not None else None
        F[t] = {"prior": p, "talz": talz, "ret": r, "net": n}
    return F

def target(y):
    """Full-season efficiency rating for season y (same scale as the prior)."""
    s = B.S[y]; e = s.eff(99, B.AU)
    m = np.mean([v for k, v in e.items() if k in s.fbs])
    return {k: v - m for k, v in e.items()}

def design(F, t, kind):
    f = F[t]
    row = [1.0, f["prior"], f["talz"]]
    if kind in ("ret", "full"):
        row += [f["ret"] - 0.6, f["prior"] * (f["ret"] - 0.6)]
    if kind == "full":
        row += [f["net"]]
    return row

FEAT = {y: features(y) for y in B.SEASONS + [2026]}
TGT = {y: target(y) for y in B.SEASONS}

def fit(kind, years):
    X, Y = [], []
    for y in years:
        for t, f in FEAT[y].items():
            if t in TGT[y] and (kind != "full" or f["net"] is not None) and (kind == "base" or f["ret"] is not None):
                X.append(design(FEAT[y], t, kind)); Y.append(TGT[y][t])
    X, Y = np.array(X), np.array(Y)
    lam = np.eye(X.shape[1]) * 5.0; lam[0, 0] = 0
    coef = np.linalg.solve(X.T @ X + lam, X.T @ Y)
    resid = Y - X @ coef
    return coef, float(np.sqrt(np.mean(resid ** 2))), len(Y)

MODELS = {"base": fit("base", [2021, 2022, 2023, 2024]),
          "ret": fit("ret", [2021, 2022, 2023, 2024]),
          "full": fit("full", [2021, 2022, 2023, 2024])}

def kind_for(y):
    F = next(iter(FEAT[y].values()))
    if F["ret"] is None: return "base"
    if F["net"] is None: return "ret"
    return "full"

def new_prior(y):
    k = kind_for(y); coef = MODELS[k][0]
    p = {t: float(np.dot(design(FEAT[y], t, k), coef)) for t in FEAT[y]}
    m = np.mean(list(p.values()))
    p = {t: v - m for t, v in p.items()}
    p[B.FCS] = B.PRIOR[y].get(B.FCS, -25.0)
    return p, k

def prior_accuracy(y, P):
    T = TGT[y]; ts = [t for t in P if t in T and t in B.S[y].fbs]
    return round(float(np.mean([abs(P[t] - T[t]) for t in ts])), 2)

if __name__ == "__main__":
    for k, (c, rmse, n) in MODELS.items():
        print("model", k, "n", n, "rmse", round(rmse, 2), "coef", [round(x, 3) for x in c])
    OLD = {y: dict(B.PRIOR[y]) for y in B.PRIOR}
    NEW = {}
    for y in B.SEASONS + [2026]:
        NEW[y], k = new_prior(y)
        if y in TGT:
            print(y, k, "prior MAE vs season rating: old", prior_accuracy(y, OLD[y]), "new", prior_accuracy(y, NEW[y]))
        else:
            print(y, k)
    json.dump({str(y): NEW[y] for y in NEW}, open("out/prior_v2.json", "w"))
    json.dump({k: [list(map(float, v[0])), v[1], v[2]] for k, v in MODELS.items()}, open("out/prior_v2_models.json", "w"))
