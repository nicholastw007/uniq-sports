import json, numpy as np
import backtest as B
P=dict(json.load(open("out/backtest_params.json")),f2020=1.0); SD=15.0
res={}
for y in B.SEASONS+[2026]: res[y]=B.summarize(B.run(P,[y],SD),str(y))
res["train"]=B.summarize(B.run(P,[2021,2022,2023,2024],SD),"2021-24 tuning")
allr=B.run(P,B.SEASONS,SD); res["all"]=B.summarize(allr,"2020-25 all")
buckets={"Weeks 1-3":(1,3),"Weeks 4-7":(4,7),"Weeks 8-11":(8,11),"Weeks 12+":(12,99)}
res["byweek"]={k:B.summarize([r for r in allr if a<=r[1]<=b],k) for k,(a,b) in buckets.items()}
for k,v in res.items(): print(k,v)
json.dump({"params":P,"sd":SD,"results":{str(k):v for k,v in res.items()}},open("out/backtest_results.json","w"),indent=1)
