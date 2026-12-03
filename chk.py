import json, numpy as np, backtest as B
_N={int(k):v for k,v in json.load(open("out/prior_v2.json")).items()}
for y in _N: B.PRIOR[y]={**B.PRIOR[y],**{k:v for k,v in _N[y].items() if k!=B.FCS}}
P=json.load(open("out/params_v2.json"))
def mkt(y):
    o={}
    for g in json.load(open(f"hist/lines{y}.json")):
        sp=[l["spread"] for l in g.get("lines",[]) if l.get("spread") is not None]
        if sp:o[g["id"]]=-float(np.median(sp))
    return o
rows=[]
for y in B.SEASONS+[2026]:
    M=mkt(y)
    for r in B.run(P,[y],15.0):
        if r[7] in M: rows.append((r[1],r[2],r[3],M[r[7]],r[6]))
R=np.array(rows,dtype=float)
for lab,sel in [("FCS games",R[:,4]==1),("FBS vs FBS",R[:,4]==0)]:
    for wl,ws in [("wk1-3",R[:,0]<=3),("wk4+",R[:,0]>=4)]:
        S=R[sel&ws]; print(lab,wl,len(S),"uniq",round(np.mean(abs(S[:,2]-S[:,1])),2),"mkt",round(np.mean(abs(S[:,2]-S[:,3])),2))
