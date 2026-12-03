import json, math, itertools, numpy as np
import backtest as B
_N = {int(k): v for k, v in json.load(open("out/prior_v2.json")).items()}
OLDP = {y: dict(B.PRIOR[y]) for y in B.PRIOR}
NEW = {y: {**OLDP[y], **{k: v for k, v in _N[y].items() if k != B.FCS}} for y in _N}
BT = json.load(open("out/backtest_results.json")); P0 = BT["params"]; SD = 15.0
train=[2021,2022,2023,2024]
def mae(P, ys): return B.summarize(B.run(P, ys, SD))["mae"]
# tune with new prior
B.PRIOR.update(NEW)
best=None
for c,w,hfa in itertools.product([2,3,4,6,8],[0.4,0.5,0.6],[3.0,3.5]):
    P=dict(P0,c=c,w=w,hfa=hfa,s=1.0,f2020=1.0); m=mae(P,train)
    if best is None or m<best[0]: best=(m,P)
print("best v2", best)
P2=best[1]
json.dump(P2, open("out/params_v2.json","w"))
# market comparison
def mkt(y):
    out={}
    for g in json.load(open(f"hist/lines{y}.json")):
        sp=[l["spread"] for l in g.get("lines",[]) if l.get("spread") is not None]
        if sp: out[g["id"]]=-float(np.median(sp))
    return out
MK={y:mkt(y) for y in B.SEASONS+[2026]}
def compare(P, label):
    rows=[]
    for y in B.SEASONS+[2026]:
        for r in B.run(P,[y],SD):
            if r[7] in MK[y]: rows.append((y,r[1],r[2],r[3],MK[y][r[7]]))
    R=np.array(rows)
    out={}
    def s(Rs):
        y,wk,u,a,m=Rs.T; d=u-m; sel=(d!=0)&(a!=m)
        X=np.c_[m,u]; coef,*_=np.linalg.lstsq(X,a,rcond=None)
        return {"n":len(Rs),"uniq":round(float(np.mean(abs(a-u))),2),"mkt":round(float(np.mean(abs(a-m))),2),
                "uwin":round(100*float(np.mean((u>0)==(a>0))),1),"mwin":round(100*float(np.mean((m>0)==(a>0))),1),
                "ats":round(100*float(np.mean(np.sign(d[sel])==np.sign(a[sel]-m[sel]))),1),
                "ats5":round(100*float(np.mean(np.sign(d[sel&(abs(d)>=5)])==np.sign((a-m)[sel&(abs(d)>=5)]))),1),
                "uniq_wt":round(float(coef[1]),3),
                "blend_mae":round(float(np.mean(abs(a-(0.85*m+0.15*u)))),2)}
    for k,f in {"all":lambda r:True,"2020":lambda r:r[0]==2020,"2021-24":lambda r:2021<=r[0]<=2024,"test25-26":lambda r:r[0]>=2025,"2025":lambda r:r[0]==2025,"2026":lambda r:r[0]==2026,
                "wk1-3":lambda r:r[1]<=3,"wk4-7":lambda r:4<=r[1]<=7,"wk8+":lambda r:r[1]>=8}.items():
        out[k]=s(np.array([r for r in R if f(r)]))
    print(label); [print(" ",k,v) for k,v in out.items()]
    return out
old=json.load(open('out/v2_results.json'))['old']  # v1.1 baseline from previous run
B.PRIOR.clear(); B.PRIOR.update(NEW)
new=compare(P2,"NEW prior (v2)")
elo=B.summarize(B.run(P2,B.SEASONS+[2026],SD))
print("v2 vs elo all seasons:", {k:elo[k] for k in ["elo_winner_pct","uniq_winner_pct_same","elo_brier","uniq_brier_same","mae","winner_pct"]})
per={str(y):B.summarize(B.run(P2,[y],SD)) for y in B.SEASONS+[2026]}
json.dump({"params":P2,"old":old,"new":new,"elo_by_season":per},open("out/v2_results.json","w"),indent=1)
