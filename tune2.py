import engine as E, numpy as np
P25 = E.build(99, 100, 2, 1.0, adv_rows=E.adv25)["eff"]
def bt(au, am, w, wp, train_to=9):
    R = E.build(train_to, au, am, w); p=dict(R["power"]); hfa=R["hfa"]
    m25=np.mean([v for k,v in P25.items() if k in E.FBS])
    for t in p:
        if t in P25: p[t]=(1-wp)*p[t]+wp*(P25[t]-m25)
    e=[];r=0
    for g in E.games:
        if not g["completed"] or g["week"]<=train_to or g["week"]>13: continue
        h,a=E.norm(g["homeTeam"]),E.norm(g["awayTeam"])
        pred=p[h]-p[a]+(0 if g["neutralSite"] else hfa); act=g["homePoints"]-g["awayPoints"]
        e.append(act-pred); r+=(pred>0)==(act>0)
    e=np.array(e); return round(float(np.mean(np.abs(e))),3), round(r/len(e),3), round(float(np.std(e)),2)
for au in [20,50,100]:
    for am in [0.5,1,2]:
        print(au,am,[bt(au,am,0.7,wp) for wp in [0,0.1,0.2]])
