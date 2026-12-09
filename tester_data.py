import json, numpy as np
d=json.load(open('out/uniq_cfb_2026.json'))
ml={}
for g in json.load(open('hist/lines2026.json')):
    hs=[l['homeMoneyline'] for l in g.get('lines',[]) if l.get('homeMoneyline') is not None]
    as_=[l['awayMoneyline'] for l in g.get('lines',[]) if l.get('awayMoneyline') is not None]
    if hs and as_: ml[(g['homeTeam'],g['awayTeam'])]=(float(np.median(hs)),float(np.median(as_)))
def imp(o): return 100/(o+100) if o>0 else -o/(-o+100)
for p in d['upcoming']:
    if p.get('bowl'): continue   # bowls_build.py sets bowl moneylines from the postseason file
    m=ml.get((p['home'],p['away']))
    if m:
        ph,pa=imp(m[0]),imp(m[1]); p['mktHomeWin']=round(ph/(ph+pa),3); p['ml']=[int(m[0]),int(m[1])]
L=json.load(open('out/lines_results.json')); Q=d['meta']['qbq']
d['meta']['vegas']={"uniq":Q['after'],"mkt":Q['mkt'],"n":Q['n'],"ats":L['all']['ats']['edge>=0'][1],"wk13":[L['wk1-3']['uniq_mae'],L['wk1-3']['mkt_mae']],"wk8":[L['wk8+']['uniq_mae'],L['wk8+']['mkt_mae']]}
json.dump(d,open('out/uniq_tester.json','w'),separators=(',',':'))
for p in d['upcoming']: print(p['away'],p['home'],p.get('ml'),p.get('mktHomeWin'),p['homeWin'])
