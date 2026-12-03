import itertools, json
import backtest as B
train=[2021,2022,2023,2024]; best=None
for w,c,s,hfa in itertools.product([0.2,0.35,0.5,0.6],[0.5,1,2,3],[1.0,1.15,1.3],[3.0,3.5,4.0,4.5]):
    P=dict(B.BASE,w=w,c=c,s=s,hfa=hfa); m=B.summarize(B.run(P,train))["mae"]
    if best is None or m<best[0]: best=(m,P)
print("BEST",best)
P=best[1]
for f in [0.5,0.75,1.0]: print("f2020",f,B.summarize(B.run(dict(P,f2020=f),[2021]))["mae"])
for sd in [14,15,16,17,18]: print("sd",sd,B.summarize(B.run(P,train,sd))["brier"])
json.dump(P,open("out/backtest_params.json","w"))
