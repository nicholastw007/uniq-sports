import json, numpy as np
D=json.load(open("out/qb_rows.json")); rows=D["rows"]
def pen(f, a, b):
    if not f or not f[0]: return 0.0
    return a + b*((f[1]-7.2) if f[1] else 0.0)
def fit(train):
    X=[];Y=[]
    for r in train:
        for side,sign in (("home",1),("away",-1)):
            f=r[side]
            if f and f[0]: X.append([1,(f[1]-7.2) if f[1] else 0.0]); Y.append(sign*(r["act"]-r["sp"]))
    X=np.array(X);Y=np.array(Y); lam=np.diag([2.0,20.0])
    return np.linalg.solve(X.T@X+lam,X.T@Y)
out={}
allb=[];alla=[];allm=[];aff_b=[];aff_a=[];aff_m=[]
for test in (2024,2025,2026):
    a,b=fit([r for r in rows if r["y"]!=test])
    for r in rows:
        if r["y"]!=test: continue
        adj=r["sp"]+pen(r["home"],a,b)-pen(r["away"],a,b)
        allb.append(abs(r["act"]-r["sp"])); alla.append(abs(r["act"]-adj)); allm.append(abs(r["act"]-r["mkt"]))
        if (r["home"] and r["home"][0]) or (r["away"] and r["away"][0]):
            aff_b.append(abs(r["act"]-r["sp"])); aff_a.append(abs(r["act"]-adj)); aff_m.append(abs(r["act"]-r["mkt"]))
    out[test]=(round(float(a),2),round(float(b),2))
print("held-out penalties (base, per ypa):",out)
print("ALL games  n=%d  UNIQ %.2f -> with QB adj %.2f   market %.2f"%(len(allb),np.mean(allb),np.mean(alla),np.mean(allm)))
print("QB-change games n=%d  UNIQ %.2f -> %.2f   market %.2f"%(len(aff_b),np.mean(aff_b),np.mean(aff_a),np.mean(aff_m)))
a,b=fit(rows); print("final penalty: %.2f pts + %.2f per yard/attempt the usual QB is above 7.2"%(a,b))
json.dump({"base":float(a),"per_ypa":float(b),"heldout":{str(k):v for k,v in out.items()},
           "all":[len(allb),float(np.mean(allb)),float(np.mean(alla)),float(np.mean(allm))],
           "affected":[len(aff_b),float(np.mean(aff_b)),float(np.mean(aff_a)),float(np.mean(aff_m))]},open("out/qb_adj.json","w"))
