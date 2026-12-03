"""QB-change study: does UNIQ (and the market) miss when a team starts someone other than its usual QB?"""
import json, glob, re, collections, numpy as np
import backtest as B
_N={int(k):v for k,v in json.load(open("out/prior_v2.json")).items()}
for y in _N: B.PRIOR[y]={**B.PRIOR[y],**{k:v for k,v in _N[y].items() if k!=B.FCS}}
P=json.load(open("out/params_v2.json")); SD=15.0

# starters: QB with most attempts per team per game
start={}   # (gid, team) -> (qb_id, name, att, yds)
for f in glob.glob("qbdata/QB*.txt"):
    for line in open(f).read().splitlines():
        if not line.strip(): continue
        g=json.loads(line)
        for t in g["teams"]:
            att={}; yds={}; nm={}
            for c in t["categories"]:
                for ty in c["types"]:
                    for a in ty["athletes"]:
                        nm[a["id"]]=a["name"]
                        if ty["name"]=="C/ATT":
                            try: att[a["id"]]=int(a["stat"].split("/")[1])
                            except: pass
                        if ty["name"]=="YDS":
                            try: yds[a["id"]]=int(a["stat"])
                            except: pass
            if att:
                q=max(att,key=att.get)
                start[(g["id"],t["team"])]=(q,nm[q],att[q],yds.get(q,0))
print("starter records",len(start))

def mkt(y):
    o={}
    for g in json.load(open(f"hist/lines{y}.json")):
        sp=[l["spread"] for l in g.get("lines",[]) if l.get("spread") is not None]
        if sp:o[g["id"]]=-float(np.median(sp))
    return o

rows=[]
for y in (2024,2025,2026):
    s=B.S[y]; M=mkt(y)
    recs={r[7]:r for r in B.run(P,[y],SD)}
    hist=collections.defaultdict(list)     # team -> list of starter ids in prior games
    ypa=collections.defaultdict(lambda:[0,0])  # qb -> [yds, att] season to date
    for g in sorted(s.done,key=lambda g:(g["week"],g["startDate"])):
        gid=g["id"]
        flags={}
        for side in ("home","away"):
            t=g[f"{side}Team"]; st=start.get((gid,t))
            prev=hist[t]
            if st and len(prev)>=2:
                usual=collections.Counter(prev).most_common(1)[0]
                usual_id, usual_n = usual
                changed = st[0]!=usual_id and usual_n>=2
                uy=ypa[usual_id]; sy=ypa[st[0]]
                u_ypa = uy[0]/uy[1] if uy[1]>=40 else None
                flags[side]=(changed, u_ypa, sy[1])
            else:
                flags[side]=None
        r=recs.get(gid)
        if r and gid in M:
            rows.append(dict(y=y,wk=g["week"],gid=gid,sp=r[2],act=r[3],mkt=M[gid],home=flags["home"],away=flags["away"]))
        for side in ("home","away"):
            t=g[f"{side}Team"]; st=start.get((gid,t))
            if st:
                hist[t].append(st[0]); ypa[st[0]][0]+=st[3]; ypa[st[0]][1]+=st[2]

# residuals from the affected team's point of view
res_u=[];res_m=[];info=[]
for r in rows:
    for side,sign in (("home",1),("away",-1)):
        f=r[side]
        if f and f[0]:
            res_u.append(sign*(r["act"]-r["sp"])); res_m.append(sign*(r["act"]-r["mkt"])); info.append((r["y"],f[1],f[2]))
res_u=np.array(res_u); res_m=np.array(res_m)
print("games with QB change (team-games):",len(res_u))
print("UNIQ miss for the changed team: mean %.2f (sd %.1f)"%(res_u.mean(),res_u.std()))
print("Market miss for the changed team: mean %.2f"%res_m.mean())
# scale by quality of the missing usual starter (season-to-date yards/attempt vs ~7.2 avg)
q=[(ru, (i[1]-7.2) if i[1] else 0.0) for ru,i in zip(res_u,info)]
X=np.array([[1,qq] for _,qq in q]); Y=np.array([ru for ru,_ in q])
coef=np.linalg.lstsq(X,Y,rcond=None)[0]; print("fit: miss = %.2f + %.2f*(usual QB ypa - 7.2)"%tuple(coef))
for y in (2024,2025,2026):
    a=np.array([ru for ru,i in zip(res_u,info) if i[0]==y]); print(y,len(a),"mean UNIQ miss %.2f"%a.mean())
json.dump({"rows":rows,"coef":list(map(float,coef))},open("out/qb_rows.json","w"))
