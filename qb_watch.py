import json, glob, collections
g26={x['id']:x for x in json.load(open('hist/games2026.json'))}
st=collections.defaultdict(list)
for f in glob.glob('qbdata/QB2026w*.txt'):
    for line in open(f).read().splitlines():
        if not line.strip(): continue
        g=json.loads(line); wk=g26.get(g['id'],{}).get('week')
        if wk is None: continue
        for t in g['teams']:
            att={}; nm={}
            for c in t['categories']:
                for ty in c['types']:
                    for a in ty['athletes']:
                        nm[a['id']]=a['name']
                        if ty['name']=='C/ATT':
                            try: att[a['id']]=int(a['stat'].split('/')[1])
                            except: pass
            if att: q=max(att,key=att.get); st[t['team']].append((wk,nm[q]))
def note(team):
    v=sorted(st.get(team,[]))
    if len(v)<3: return None
    usual,n=collections.Counter(x[1] for x in v).most_common(1)[0]
    last=v[-1][1]; recent=[x[1] for x in v[-3:]]
    if last!=usual:
        k=sum(1 for x in v if x[1]==last)
        return f"{team}: {last} has started the last {sum(1 for x in reversed(v) if x[1]==last and True) if False else next((i for i,x in enumerate(reversed(v)) if x[1]!=last), len(v))} games; {usual} started {n} this season"
    if any(r!=usual for r in recent):
        miss=[x for x in v[-3:] if x[1]!=usual]
        return f"{team}: {usual} is back as starter after missing week{'s' if len(miss)>1 else ''} {', '.join(str(x[0]) for x in miss)}"
    return None
d=json.load(open('out/uniq_cfb_2026.json'))
for p in d['upcoming']:
    p['qb']=[x for x in (note(p['away']),note(p['home'])) if x]
q=json.load(open('out/qb_adj.json'))
d['meta']['qb']={"base":round(q["base"],1),"games":q["affected"][0],"before":round(q["affected"][1],2),"after":round(q["affected"][2],2),"mkt":round(q["affected"][3],2)}
json.dump(d,open('out/uniq_cfb_2026.json','w'),separators=(',',':'))
for p in d['upcoming']: print(p['away'],'@',p['home'],p['qb'])
