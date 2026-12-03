import json, glob, collections, math
Q=json.load(open("out/qbq.json")); K, BACK = Q["k"], Q["backup"]
g26={x['id']:x for x in json.load(open('hist/games2026.json'))}
team=collections.defaultdict(lambda:[0,0]); qb=collections.defaultdict(lambda:[0,0]); last={}; names={}
recs=[]
for f in glob.glob('qbdata/QB2026w*.txt'):
    for line in open(f).read().splitlines():
        if not line.strip(): continue
        g=json.loads(line); G=g26.get(g['id'])
        if not G: continue
        for t in g['teams']:
            att={};yds={};nm={}
            for c in t['categories']:
                for ty in c['types']:
                    for a in ty['athletes']:
                        nm[a['id']]=a['name']
                        try:
                            if ty['name']=='C/ATT': att[a['id']]=int(a['stat'].split('/')[1])
                            if ty['name']=='YDS': yds[a['id']]=int(a['stat'])
                        except ValueError: pass
            if att:
                q=max(att,key=att.get); recs.append((G['week'],G['startDate'],t['team'],q,nm[q],att[q],yds.get(q,0)))
for wk,_,t,q,nm,a,yd in sorted(recs):
    team[t][0]+=yd; team[t][1]+=a; qb[q][0]+=yd; qb[q][1]+=a; last[t]=q; names[q]=nm
def adj(t):
    if t not in last or team[t][1]<60: return 0.0, None
    q=last[t]; tyd=team[t][0]/team[t][1]
    qy=qb[q][0]/qb[q][1] if qb[q][1]>=40 else BACK
    return K*(qy-tyd), f"{names[q]} {qy:.1f} yds/att vs team {tyd:.1f}" if qb[q][1]>=40 else f"{names[q]} (under 40 attempts this season)"
d=json.load(open('out/uniq_cfb_2026.json'))
SD=d['meta']['sd']
phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
for p in d['upcoming']:
    base=p.get('spread_base',p['spread'])
    ah,nh=adj(p['home']); aa,na=adj(p['away'])
    p['spread_base']=base; p['qbadj']=round(ah-aa,1)
    p['spread']=round(base+ah-aa,1); p['homeWin']=round(phi(p['spread']/SD),3)
    p['qbnote']=[x for x in (f"{p['away']}: {na}" if na and abs(aa)>=0.5 else None, f"{p['home']}: {nh}" if nh and abs(ah)>=0.5 else None) if x]
    print(f"{p['away']:>20} @ {p['home']:<18} base {base:+5.1f} qb {ah-aa:+4.1f} -> {p['spread']:+5.1f}  mkt {p.get('mkt')}", p['qbnote'])
d['meta']['qbq']={"k":K,"backup":BACK,"before":13.02,"after":12.93,"mkt":11.92,"n":2637}
json.dump(d,open('out/uniq_cfb_2026.json','w'),separators=(',',':'))
