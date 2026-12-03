import json, numpy as np, collections, itertools
import backtest as B
_N={int(k):v for k,v in json.load(open("out/prior_v2.json")).items()}
for y in _N: B.PRIOR[y]={**B.PRIOR[y],**{k:v for k,v in _N[y].items() if k!=B.FCS}}
import qbw; qbw.WQ=1.0
P=json.load(open("out/params_v2.json")); SD=15.0
def mkt(y):
    o={}
    for g in json.load(open(f"hist/lines{y}.json")):
        sp=[l["spread"] for l in g.get("lines",[]) if l.get("spread") is not None]
        if sp:o[g["id"]]=-float(np.median(sp))
    return o
data=[]
for y in (2024,2025,2026):
    s=B.S[y]; M=mkt(y); recs={r[7]:r for r in B.run(P,[y],SD)}
    team=collections.defaultdict(lambda:[0,0]); qb=collections.defaultdict(lambda:[0,0])
    for wk in sorted({g["week"] for g in s.done}):
        games=[g for g in s.done if g["week"]==wk]
        for g in games:
            feats={}
            for side in ("homeTeam","awayTeam"):
                t=g[side]; st=qbw.START.get((g["id"],t))
                ty=team[t]; tq=qb[st[0]] if st else [0,0]
                feats[side]=(ty[0]/ty[1] if ty[1]>=60 else None, tq[0]/tq[1] if tq[1]>=40 else None, tq[1])
            r=recs.get(g["id"])
            if r and g["id"] in M: data.append((y,wk,r[2],r[3],M[g["id"]],feats["homeTeam"],feats["awayTeam"]))
        for g in games:
            for side in ("homeTeam","awayTeam"):
                st=qbw.START.get((g["id"],g[side]))
                if st:
                    team[g[side]][0]+=st[3]; team[g[side]][1]+=st[2]; qb[st[0]][0]+=st[3]; qb[st[0]][1]+=st[2]
def adj_val(f,k,backup):
    tyd,qyd,qatt=f
    if tyd is None: return 0.0
    q=qyd if qyd is not None else backup
    return k*(q-tyd)
def score(rows,k,backup):
    return np.mean([abs(r[3]-(r[2]+adj_val(r[5],k,backup)-adj_val(r[6],k,backup))) for r in rows])
grid=list(itertools.product([0.5,0.75,1,1.25,1.5],[1.0,1.5,2.0,2.5,3.0,3.5]))
for test in (2024,2025,2026):
    tr=[r for r in data if r[0]!=test]; te=[r for r in data if r[0]==test]
    k,b=min(grid,key=lambda kb:score(tr,*kb))
    print(test,"fit k=%s backup_ypa=%s"%(k,b),"test MAE %.3f -> %.3f"%(score(te,0,6),score(te,k,b)))
k,b=min(grid,key=lambda kb:score(data,*kb)); print("all-data fit k=%s backup=%s"%(k,b))
# held-out combined
tot0=[];tot1=[];mk=[]
for test in (2024,2025,2026):
    tr=[r for r in data if r[0]!=test]; te=[r for r in data if r[0]==test]
    kk,bb=min(grid,key=lambda kb:score(tr,*kb))
    for r in te:
        tot0.append(abs(r[3]-r[2])); tot1.append(abs(r[3]-(r[2]+adj_val(r[5],kk,bb)-adj_val(r[6],kk,bb)))); mk.append(abs(r[3]-r[4]))
print("held-out all games: %.3f -> %.3f (market %.3f, n=%d)"%(np.mean(tot0),np.mean(tot1),np.mean(mk),len(mk)))
json.dump({"k":k,"backup":b},open("out/qbq.json","w"))
