import json, numpy as np, collections
import backtest as B
_N={int(k):v for k,v in json.load(open("out/prior_v2.json")).items()}
for y in _N: B.PRIOR[y]={**B.PRIOR[y],**{k:v for k,v in _N[y].items() if k!=B.FCS}}
import qbw
P=json.load(open("out/params_v2.json")); SD=15.0
def mkt(y):
    o={}
    for g in json.load(open(f"hist/lines{y}.json")):
        sp=[l["spread"] for l in g.get("lines",[]) if l.get("spread") is not None]
        if sp:o[g["id"]]=-float(np.median(sp))
    return o
MK={y:mkt(y) for y in (2024,2025,2026)}
def changed_flags(y):
    """per game: does each team start a QB different from its most recent game's starter?"""
    s=B.S[y]; last={}; out={}
    for g in sorted(s.done,key=lambda g:(g["week"],g["startDate"])):
        f={}
        for side in ("homeTeam","awayTeam"):
            st=qbw.START.get((g["id"],g[side])); t=g[side]
            f[side]=(st is not None and t in last and st[0]!=last[t])
        out[g["id"]]=f
        for side in ("homeTeam","awayTeam"):
            st=qbw.START.get((g["id"],g[side]))
            if st: last[g[side]]=st[0]
    return out
FL={y:changed_flags(y) for y in (2024,2025,2026)}
def evaluate(wq):
    qbw.WQ=wq; B.CACHE.clear()
    res={}
    for y in (2024,2025,2026):
        rows=[]
        for r in B.run(P,[y],SD):
            if r[7] in MK[y]: rows.append((r[2],r[3],MK[y][r[7]],FL[y].get(r[7],{})))
        res[y]=rows
    return res
def mae(rows, f=lambda r:True):
    R=[r for r in rows if f(r)]
    return len(R), np.mean([abs(r[1]-r[0]) for r in R]), np.mean([abs(r[1]-r[2]) for r in R])
chg=lambda r: r[3].get("homeTeam") or r[3].get("awayTeam")
for wq in (1.0,0.7,0.5,0.3,0.15):
    res=evaluate(wq); allr=sum(res.values(),[])
    n,u,m=mae(allr); nc,uc,mc=mae(allr,chg)
    per=" ".join(f"{y}:{mae(res[y])[1]:.2f}" for y in res)
    print(f"WQ={wq}: all {u:.3f} (mkt {m:.2f}, n={n}) | QB-switch games {uc:.2f} (mkt {mc:.2f}, n={nc}) | {per}")
