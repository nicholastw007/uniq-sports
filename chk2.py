import json, numpy as np, backtest as B
_N={int(k):v for k,v in json.load(open("out/prior_v2.json")).items()}
for y in _N: B.PRIOR[y]={**B.PRIOR[y],**{k:v for k,v in _N[y].items() if k!=B.FCS}}
exec(open("chk.py").read().split("P=json.load")[1].join(["P=json.load",""]) if False else "")
