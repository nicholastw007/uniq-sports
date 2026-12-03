import json, math, numpy as np
import backtest as B
BT=json.load(open("out/backtest_results.json")); P=BT["params"]; SD=BT["sd"]
def mkt(y):
    out={}
    for g in json.load(open(f"hist/lines{y}.json")):
        sp=[l["spread"] for l in g.get("lines",[]) if l.get("spread") is not None]
        op=[l["spreadOpen"] for l in g.get("lines",[]) if l.get("spreadOpen") is not None]
        ou=[l["overUnder"] for l in g.get("lines",[]) if l.get("overUnder") is not None]
        if sp: out[g["id"]]=(-float(np.median(sp)), -float(np.median(op)) if op else None, float(np.median(ou)) if ou else None)
    return out
phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
rows=[]
for y in B.SEASONS+[2026]:
    M=mkt(y)
    for r in B.run(P,[y],SD):
        if r[7] in M: rows.append((y,r[1],r[2],r[3],M[r[7]][0],M[r[7]][1]))
rows=np.array([(a,b,c,d,e,f if f is not None else np.nan) for a,b,c,d,e,f in rows],float)
def summ(R,label):
    y,wk,u,act,m,op=R.T
    res={"label":label,"games":len(R),
      "uniq_mae":round(float(np.mean(abs(act-u))),2),"mkt_mae":round(float(np.mean(abs(act-m))),2),
      "uniq_win":round(100*float(np.mean((u>0)==(act>0))),1),"mkt_win":round(100*float(np.mean((m>0)==(act>0))),1)}
    pu=np.array([phi(x/SD) for x in u]); pm=np.array([phi(x/SD) for x in m]); w=(act>0).astype(float)
    res["uniq_brier"]=round(float(np.mean((pu-w)**2)),4); res["mkt_brier"]=round(float(np.mean((pm-w)**2)),4)
    om=~np.isnan(op)
    if om.sum()>50: res["open_mae"]=round(float(np.mean(abs(act[om]-op[om]))),2); res["uniq_mae_open_games"]=round(float(np.mean(abs(act[om]-u[om]))),2)
    # ATS: pick the side UNIQ likes relative to the closing line
    ats={}
    for thr in [0,3,5,7]:
        d=u-m; sel=(abs(d)>=thr)&(act!=m)&(abs(d)>0)
        winr=np.mean(np.sign(d[sel])==np.sign(act[sel]-m[sel])) if sel.sum() else float('nan')
        ats[f"edge>={thr}"]=(int(sel.sum()),round(100*float(winr),1))
    res["ats"]=ats
    # does UNIQ add information beyond the market? regress actual on market and uniq
    X=np.c_[m,u]; coef,*_=np.linalg.lstsq(X,act,rcond=None); res["blend_coef_mkt_uniq"]=[round(float(c),3) for c in coef]
    bl=0.8*m+0.2*u; res["blend80_20_mae"]=round(float(np.mean(abs(act-bl))),2)
    return res
out={}
for y in B.SEASONS+[2026]: out[str(y)]=summ(rows[rows[:,0]==y],str(y))
out["2020-24"]=summ(rows[rows[:,0]<=2024],"2020-24"); out["test 2025-26"]=summ(rows[rows[:,0]>=2025],"2025-26 test"); out["all"]=summ(rows,"all")
for b,(a,c) in {"wk1-3":(1,3),"wk4-7":(4,7),"wk8+":(8,99)}.items():
    out[b]=summ(rows[(rows[:,1]>=a)&(rows[:,1]<=c)],b)
for k,v in out.items(): print(k,v)
json.dump(out,open("out/lines_results.json","w"),indent=1)
