"""Current-QB weighting (UNIQ v2.3).
Importing this module patches backtest.Season so that, in seasons with QB data (2024+), a team's
offensive plays and its game margins count less when they came with a different starting QB than the one
who started the team's most recent game before the prediction week.
"""
import json, glob, collections
import numpy as np
import backtest as B

WQ = 0.5          # weight for games started by a non-current QB (1.0 = off)
QB_YEARS = set()

START = {}        # (gameId, team) -> (qb_id, name, attempts, yards)
for f in glob.glob("qbdata/QB*.txt"):
    QB_YEARS.add(int(f.split("QB")[1][:4]))
    for line in open(f).read().splitlines():
        if not line.strip():
            continue
        g = json.loads(line)
        for t in g["teams"]:
            att, yds, nm = {}, {}, {}
            for c in t["categories"]:
                for ty in c["types"]:
                    for a in ty["athletes"]:
                        nm[a["id"]] = a["name"]
                        try:
                            if ty["name"] == "C/ATT": att[a["id"]] = int(a["stat"].split("/")[1])
                            if ty["name"] == "YDS": yds[a["id"]] = int(a["stat"])
                        except ValueError:
                            pass
            if att:
                q = max(att, key=att.get)
                START[(g["id"], t["team"])] = (q, nm[q], att[q], yds.get(q, 0))

MODE = "next"     # "next": the QB starting the game being predicted (confirmed via availability report)
                  # "last": the starter of the team's most recent game
OVERRIDE = {}     # team -> qb name, for live use when the confirmed starter is known

def current_qb(season, through):
    cur = {}
    for g in sorted((g for g in season.done if g["week"] <= through), key=lambda g: (g["week"], g["startDate"])):
        for side in ("homeTeam", "awayTeam"):
            st = START.get((g["id"], g[side]))
            if st: cur[g[side]] = st[0]
    if MODE == "next":
        for g in season.done:
            if g["week"] == through + 1:
                for side in ("homeTeam", "awayTeam"):
                    st = START.get((g["id"], g[side]))
                    if st: cur[g[side]] = st[0]
    if OVERRIDE:
        ids = {(t, v[1]): v[0] for (gid, t), v in START.items()}
        for t, name in OVERRIDE.items():
            if (t, name) in ids: cur[t] = ids[(t, name)]
    return cur

def _w(season, gid, team, cur):
    st = START.get((gid, team))
    c = cur.get(team)
    if st is None or c is None or st[0] == c:
        return 1.0
    return WQ

_orig_eff, _orig_margin = B.Season.eff, B.Season.margin

def eff(self, through, alpha):
    if self.y not in QB_YEARS or WQ >= 1.0:
        return _orig_eff(self, through, alpha)
    cur = current_qb(self, through)
    rows, plays = [], []
    for r in self.a:
        if r["week"] > through: continue
        t, o = self.norm(r["team"]), self.norm(r["opponent"])
        if (t not in self.fbs) and (o not in self.fbs) and not B.INDIV_FCS: continue
        off = r["offense"]
        if not off.get("plays") or off.get("ppa") is None: continue
        g = self.gm.get(r["gameId"]); h = 0
        if g and not g["neutralSite"]: h = 1 if g["homeTeam"] == r["team"] else -1
        w = _w(self, r["gameId"], r["team"], cur)
        rows.append((t, o, h, off["ppa"], off["plays"] * w)); plays.append(off["plays"])
    if len(rows) < 40: return None
    off, dfn = B.ridge_units(rows, alpha, self.fbs if B.INDIV_FCS else None)
    ppg = float(np.mean(plays))
    fb = [t for t in off if t in self.fbs]
    om, dm = np.mean([off[t] for t in fb]), np.mean([dfn[t] for t in fb])
    return {t: (off[t] - om) * ppg - (dfn[t] - dm) * ppg for t in off}

def margin(self, through, alpha):
    if self.y not in QB_YEARS or WQ >= 1.0:
        return _orig_margin(self, through, alpha)
    from scipy import sparse
    from sklearn.linear_model import Ridge
    cur = current_qb(self, through)
    rows = []
    for g in self.done:
        if g["week"] > through: continue
        h, a = self.norm(g["homeTeam"]), self.norm(g["awayTeam"])
        m = max(-28, min(28, g["homePoints"] - g["awayPoints"]))
        w = min(_w(self, g["id"], g["homeTeam"], cur), _w(self, g["id"], g["awayTeam"], cur))
        rows.append((h, a, 0 if g["neutralSite"] else 1, m, w))
    if len(rows) < 30: return None, None
    names = sorted({r[0] for r in rows} | {r[1] for r in rows}); idx = {n: i for i, n in enumerate(names)}; n = len(names)
    ri, ci, dv, y, wt = [], [], [], [], []
    fbs = self.fbs if B.INDIV_FCS else None
    for k, (hh, aa, hf, mm, w) in enumerate(rows):
        ri += [k, k, k]; ci += [idx[hh], idx[aa], n]; dv += [1.0, -1.0, float(hf)]; y.append(mm); wt.append(w)
        if fbs is not None:
            d = (0 if hh in fbs else 1) - (0 if aa in fbs else 1)
            if d: ri.append(k); ci.append(n + 1); dv.append(float(d))
    X = sparse.csr_matrix((dv, (ri, ci)), shape=(len(rows), n + (2 if fbs is not None else 1)))
    mdl = Ridge(alpha=alpha, fit_intercept=False).fit(X, np.array(y), sample_weight=np.array(wt))
    gfx = mdl.coef_[n + 1] if fbs is not None else 0.0
    r = {nm: mdl.coef_[idx[nm]] + (gfx if fbs is not None and nm not in fbs else 0) for nm in names}
    mean = np.mean([v for k, v in r.items() if k in self.fbs])
    return {k: v - mean for k, v in r.items()}, mdl.coef_[n]

B.Season.eff = eff
B.Season.margin = margin

# Season objects need their year for the check above
for _y, _s in B.S.items():
    _s.y = _y
