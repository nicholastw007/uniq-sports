"""UNIQ History: final ratings and team pages for every season 2020-2025, plus conference records for all seasons."""
import json, math, os, collections
import numpy as np
import backtest as B

_N = {int(k): v for k, v in json.load(open("out/prior_v2.json")).items()}
for _y in _N:
    B.PRIOR[_y] = {**B.PRIOR[_y], **{k: v for k, v in _N[_y].items() if k != B.FCS}}
P = json.load(open("out/params_v2.json")); SD = 15.0
INFO = {t["school"]: t for t in json.load(open("raw/teams.json"))}

def phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))

def norm_fbs(d, fbs):
    m = np.mean([v for k, v in d.items() if k in fbs])
    return {k: v - m for k, v in d.items()}

def unit_split(s, path):
    """Opponent-adjusted offense/defense for one metric path, plus raw averages."""
    rows, plays, raw_o, raw_d = [], [], collections.defaultdict(lambda: [0.0, 0.0]), collections.defaultdict(lambda: [0.0, 0.0])
    for r in s.a:
        t, o = r["team"], r["opponent"]
        off = r["offense"]; v = off
        for k in path: v = v.get(k) if isinstance(v, dict) else None
        if v is None or not off.get("plays"): continue
        g = s.gm.get(r["gameId"]); h = 0
        if g and not g["neutralSite"]: h = 1 if g["homeTeam"] == t else -1
        rows.append((t, o, h, float(v), float(off["plays"]))); plays.append(off["plays"])
        raw_o[t][0] += v * off["plays"]; raw_o[t][1] += off["plays"]
        raw_d[o][0] += v * off["plays"]; raw_d[o][1] += off["plays"]
    off, dfn = B.ridge_units(rows, B.AU, s.fbs)
    return off, dfn, float(np.mean(plays)), {t: a / b for t, (a, b) in raw_o.items() if b}, {t: a / b for t, (a, b) in raw_d.items() if b}

def rank(d, teams, high=True):
    order = sorted(teams, key=lambda t: d.get(t, -1e9 if high else 1e9), reverse=high)
    return {t: i + 1 for i, t in enumerate(order)}

def conf_of(s):
    c = collections.defaultdict(collections.Counter)
    for g in s.g:
        if g.get("homeConference"): c[g["homeTeam"]][g["homeConference"]] += 1
        if g.get("awayConference"): c[g["awayTeam"]][g["awayConference"]] += 1
    return {t: v.most_common(1)[0][0] for t, v in c.items()}

def conf_records(s):
    rec = collections.defaultdict(lambda: [0, 0])
    champs = {}
    tids = title_ids(s)
    for g in s.done:
        hw = g["homePoints"] > g["awayPoints"]
        if g["id"] in tids:
            champs[g.get("homeConference") or ""] = g["homeTeam"] if hw else g["awayTeam"]
            continue
        if not g.get("conferenceGame"): continue
        if False:
            champs[g.get("homeConference") or ""] = g["homeTeam"] if hw else g["awayTeam"]
            continue
        rec[g["homeTeam"]][0 if hw else 1] += 1
        rec[g["awayTeam"]][1 if hw else 0] += 1
    return rec, champs

_TITLE = {}
def title_ids(s):
    """A conference's title game: labeled 'Championship', or its only conference game in its final week (week 14+)."""
    if id(s) in _TITLE: return _TITLE[id(s)]
    ids = set(); byconf = collections.defaultdict(list); size = collections.defaultdict(set)
    for g in s.g:
        hc, ac = g.get("homeConference"), g.get("awayConference")
        if hc: size[hc].add(g["homeTeam"])
        if ac: size[ac].add(g["awayTeam"])
    for g in s.g:
        hc = g.get("homeConference")
        if not hc or hc != g.get("awayConference") or hc == "FBS Independents": continue
        if "Championship" in (g.get("notes") or ""): ids.add(g["id"]); continue
        if g.get("conferenceGame"): byconf[hc].append(g)
    labeled = {g.get("homeConference") for g in s.g if g["id"] in ids}
    for c, gs in byconf.items():
        if c in labeled or len(size[c]) < 6: continue
        last = max(x["week"] for x in gs)
        lastg = [x for x in gs if x["week"] == last]
        if last < 14: continue
        if len(lastg) > 1: lastg = [x for x in lastg if x["neutralSite"]]
        if len(lastg) == 1: ids.add(lastg[0]["id"])
    _TITLE[id(s)] = ids
    return ids

def build(y):
    s = B.S[y]; fbs = sorted(s.fbs)
    pw, hfa = B.ratings(y, 99, P); pw = norm_fbs(pw, s.fbs)
    off, dfn, ppg, ro, rd = unit_split(s, ["ppa"])
    om = np.mean([off[t] for t in fbs if t in off]); dm = np.mean([dfn[t] for t in fbs if t in dfn])
    off_pts = {t: (off[t] - om) * ppg for t in off}; def_pts = {t: -(dfn[t] - dm) * ppg for t in dfn}
    metrics = {}
    for key, path in {"ppa": ["ppa"], "sr": ["successRate"], "xpl": ["explosiveness"], "rush": ["rushingPlays", "ppa"], "pass": ["passingPlays", "ppa"]}.items():
        o2, d2, _, r_o, r_d = unit_split(s, path)
        avg_o = np.mean([r_o[t] for t in fbs if t in r_o]); avg_d = np.mean([r_d[t] for t in fbs if t in r_d])
        mo = np.mean([o2[t] for t in fbs if t in o2]); md = np.mean([d2[t] for t in fbs if t in d2])
        metrics[key] = {"oR": r_o, "dR": r_d, "oA": {t: avg_o + o2[t] - mo for t in fbs if t in o2}, "dA": {t: avg_d + d2[t] - md for t in fbs if t in d2}}
    conf = conf_of(s); crec, champs = conf_records(s)
    rec = {t: [0, 0] for t in fbs}; log = collections.defaultdict(list)
    adv = {(r["gameId"], r["team"]): r for r in s.a}
    for g in sorted(s.done, key=lambda g: g["startDate"]):
        for side, opp in (("home", "away"), ("away", "home")):
            t = g[f"{side}Team"]
            if t not in s.fbs: continue
            o = g[f"{opp}Team"]; pf, pa = g[f"{side}Points"], g[f"{opp}Points"]
            rec[t][0 if pf > pa else 1] += 1
            loc = "N" if g["neutralSite"] else ("H" if side == "home" else "A")
            a = adv.get((g["id"], t))
            log[t].append({"wk": g["week"], "opp": o, "loc": loc, "pf": pf, "pa": pa, "oppR": round(pw.get(o, pw.get(B.FCS, -25)), 1),
                           "offPPA": round(a["offense"]["ppa"], 3) if a and a["offense"].get("ppa") is not None else None,
                           "defPPA": round(a["defense"]["ppa"], 3) if a and a["defense"].get("ppa") is not None else None})
    top = sorted(fbs, key=lambda t: pw[t], reverse=True); R25 = pw[top[24]]
    def la(loc): return hfa if loc == "H" else (-hfa if loc == "A" else 0)
    sos = {t: float(np.mean([x["oppR"] for x in log[t]])) if log[t] else 0.0 for t in fbs}
    res = {t: rec[t][0] - sum(phi((R25 - x["oppR"] + la(x["loc"])) / SD) for x in log[t]) for t in fbs}
    hist = collections.defaultdict(list)
    weeks = sorted({g["week"] for g in s.done})
    for wk in [w for w in weeks if w >= 3]:
        p, _ = B.ratings(y, wk, P); p = norm_fbs(p, s.fbs)
        rk = rank(p, fbs)
        for t in fbs: hist[t].append([wk, round(p[t], 1), rk[t]])
    r_p, r_o, r_d = rank(pw, fbs), rank(off_pts, fbs), rank(def_pts, fbs)
    r_ro, r_rd = rank(ro, fbs), rank(rd, fbs, high=False)
    r_res, r_sos = rank(res, fbs), rank(sos, fbs)
    teams = []
    for t in fbs:
        inf = INFO.get(t, {})
        met = {}
        for k, m in metrics.items():
            met[k] = {"offRaw": round(m["oR"].get(t, 0), 3), "offAdj": round(m["oA"].get(t, 0), 3), "defRaw": round(m["dR"].get(t, 0), 3), "defAdj": round(m["dA"].get(t, 0), 3),
                      "offRawRk": rank(m["oR"], fbs)[t], "offAdjRk": rank(m["oA"], fbs)[t], "defRawRk": rank(m["dR"], fbs, False)[t], "defAdjRk": rank(m["dA"], fbs, False)[t]}
        teams.append({"team": t, "abbr": inf.get("abbreviation") or t[:4].upper(), "mascot": inf.get("mascot"), "conf": conf.get(t, ""),
                      "color": inf.get("color") or "#5b6b7f", "alt": inf.get("alternateColor") or "#ffffff", "w": rec[t][0], "l": rec[t][1],
                      "confW": crec[t][0], "confL": crec[t][1], "champ": any(v == t for v in champs.values()),
                      "power": round(pw[t], 1), "powerRk": r_p[t], "off": round(off_pts.get(t, 0), 1), "offRk": r_o[t], "def": round(def_pts.get(t, 0), 1), "defRk": r_d[t],
                      "offRawRk": r_ro[t], "defRawRk": r_rd[t], "sos": round(sos[t], 1), "sosRk": r_sos[t], "resume": round(res[t], 2), "resumeRk": r_res[t],
                      "prior2025": round(B.PRIOR[y].get(t, 0), 1), "metrics": met, "log": log[t], "hist": hist[t]})
    meta = {"season": y, "throughWeek": max(weeks), "hfa": round(hfa, 1), "fcsRating": round(pw.get(B.FCS, -25), 1), "champs": champs}
    return teams, meta

if __name__ == "__main__":
    os.makedirs("site/seasons", exist_ok=True)
    metas = {}
    for y in [2020, 2021, 2022, 2023, 2024, 2025]:
        teams, meta = build(y)
        with open(f"site/seasons/{y}.json", "w") as f:
            f.write("[\n" + ",\n".join(json.dumps(t, separators=(",", ":")) for t in teams) + "\n]\n")
        metas[y] = meta
        top = sorted(teams, key=lambda t: t["powerRk"])[:5]
        print(y, [(t["team"], t["w"], t["l"], t["power"]) for t in top], "champs:", len(meta["champs"]))
    # 2026: add conference records to the live season file
    s = B.S[2026]; crec, champs = conf_records(s)
    d = json.load(open("out/uniq_cfb_2026.json"))
    for t in d["teams"]:
        t["confW"], t["confL"] = crec[t["team"]]; t["champ"] = False
    metas[2026] = {"season": 2026, "throughWeek": d["meta"]["throughWeek"], "hfa": d["meta"]["hfa"], "fcsRating": d["meta"]["fcsRating"], "champs": champs}
    d["meta"]["seasons"] = {str(k): v for k, v in metas.items()}
    json.dump(d, open("out/uniq_cfb_2026.json", "w"), separators=(",", ":"))
    print("2026 conf records added")
