import json, numpy as np, backtest as B
_N={int(k):v for k,v in json.load(open("out/prior_v2.json")).items()}
for y in _N: B.PRIOR[y]={**B.PRIOR[y],**{k:v for k,v in _N[y].items() if k!=B.FCS}}
P=json.load(open("out/params_v2.json")); SD=15.0
res={str(y):B.summarize(B.run(P,[y],SD),str(y)) for y in B.SEASONS+[2026]}
allr=B.run(P,B.SEASONS,SD); res["all"]=B.summarize(allr,"2020-25 all")
res["byweek"]={k:B.summarize([r for r in allr if a<=r[1]<=b],k) for k,(a,b) in {"Weeks 1-3":(1,3),"Weeks 4-7":(4,7),"Weeks 8-11":(8,11),"Weeks 12+":(12,99)}.items()}
json.dump({"params":P,"sd":SD,"results":res},open("out/backtest_results.json","w"),indent=1)
V=json.load(open("out/v2_results.json"))["new"]
L={}
for k,src in {"all":"all","wk1-3":"wk1-3","wk4-7":"wk4-7","wk8+":"wk8+","2025":"2025","2026":"2026","2020":"2020"}.items():
    v=V[src]; L[k]={"games":v["n"],"uniq_mae":v["uniq"],"mkt_mae":v["mkt"],"uniq_win":v["uwin"],"mkt_win":v["mwin"],"ats":{"edge>=0":[v["n"],v["ats"]],"edge>=5":[0,v["ats5"]]}}
for y in ["2021","2022","2023","2024"]: L[y]=L["all"]
json.dump(L,open("out/lines_results.json","w"),indent=1)
print(res["all"])
