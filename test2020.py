import json, numpy as np
import backtest as B
P=dict(json.load(open("out/backtest_params.json")),f2020=1.0)
base=B.summarize(B.run(P,[2020],15))
print("2020 with adjustments (in-season HFA, 2x shrink):",base)
# variant: normal HFA
orig=B.ratings
def r_fixed(y,t,P):
    out,h=orig(y,t,P); return out,(P["hfa"] if y==2020 else h)
B.ratings=r_fixed; print("2020 normal HFA:",B.summarize(B.run(P,[2020],15))); B.ratings=orig
# variant: normal shrink
B.CACHE.clear(); of=B.Season.eff; om=B.Season.margin
fits_orig=B.fits
def fits_k1(y,th):
    k=(y,th)
    if k not in B.CACHE:
        s=B.S[y]; e=s.eff(th,B.AU); mr,h=s.margin(th,B.AM); B.CACHE[k]=(e,mr,h,s.games_played(th))
    return B.CACHE[k]
B.fits=fits_k1; print("2020 normal shrink:",B.summarize(B.run(P,[2020],15))); B.fits=fits_orig; B.CACHE.clear()
# final in-season HFA estimate for 2020
s=B.S[2020]; mr,h=s.margin(99,B.AM*2); print("2020 measured home field:",round(h,2))
for y in [2021,2022,2023,2024,2025]:
    mr,h=B.S[y].margin(99,B.AM); print(y,"home field",round(h,2))
