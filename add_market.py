import json, numpy as np
d=json.load(open('out/uniq_cfb_2026.json'))
L=json.load(open('out/lines_results.json'))
mk={}
for g in json.load(open('hist/lines2026.json')):
    sp=[l['spread'] for l in g.get('lines',[]) if l.get('spread') is not None]
    ou=[l['overUnder'] for l in g.get('lines',[]) if l.get('overUnder') is not None]
    if sp: mk[(g['homeTeam'],g['awayTeam'])]=(-float(np.median(sp)), float(np.median(ou)) if ou else None)
for p in d['upcoming']:
    if p.get('bowl'): continue   # bowls_build.py sets bowl lines from the postseason file
    m=mk.get((p['home'],p['away']))
    if m: p['mkt']=round(m[0],1); p['total']=m[1]; p['edge']=round(p['spread']-m[0],1)
keep=['2020','2021','2022','2023','2024','2025','2026','all','wk1-3','wk4-7','wk8+']
d['meta']['market']={k:{x:L[k][x] for x in ['games','uniq_mae','mkt_mae','uniq_win','mkt_win','ats']} for k in keep}
json.dump(d,open('out/uniq_cfb_2026.json','w'),separators=(',',':'))
with open('site/teams.json','w') as f: f.write('[\n'+',\n'.join(json.dumps(t,separators=(',',':')) for t in d['teams'])+'\n]\n')
j=json.dumps({'meta':d['meta'],'upcoming':d['upcoming']},separators=(',',':')).replace('</','<\\/')
s=open('site/template.html').read(); open('site/index.html','w').write(s.replace('__INLINE__',j))
print([(p['away'],p['home'],p['spread'],p.get('mkt'),p.get('edge')) for p in d['upcoming']])
