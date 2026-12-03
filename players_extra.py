"""Schedule-adjusted player EPA (opponent pass/rush defense faced) and multi-season career index."""
import json, os, collections
import numpy as np
import backtest as B

def opp_defense(y):
    s = B.S[y]; out = {}
    for key, path in (("pass", ["passingPlays", "ppa"]), ("rush", ["rushingPlays", "ppa"])):
        rows = []
        for r in s.a:
            off = r["offense"]; v = off
            for k in path: v = v.get(k) if isinstance(v, dict) else None
            if v is None or not off.get("plays"): continue
            g = s.gm.get(r["gameId"]); h = 0
            if g and not g["neutralSite"]: h = 1 if g["homeTeam"] == r["team"] else -1
            rows.append((r["team"], r["opponent"], h, float(v), float(off["plays"])))
        _, dfn = B.ridge_units(rows, B.AU, s.fbs)
        m = np.mean([dfn[t] for t in s.fbs if t in dfn])
        sched = collections.defaultdict(list)
        for g in s.done:
            sched[g["homeTeam"]].append(g["awayTeam"]); sched[g["awayTeam"]].append(g["homeTeam"])
        # average opponent defense effect on EPA/play (positive = faced easier defenses)
        out[key] = {t: float(np.mean([dfn.get(o, m) - m for o in opps])) for t, opps in sched.items()}
    return out

KPI = {"QB": [("pass", "ATT"), ("pass", "YDS"), ("pass", "TD"), ("pass", "INT"), ("epa", "all"), ("epa", "adj")],
       "RB": [("rush", "CAR"), ("rush", "YDS"), ("rush", "TD"), ("rec", "YDS"), ("epa", "rush"), ("epa", "adj")],
       "WR": [("rec", "REC"), ("rec", "YDS"), ("rec", "TD"), ("rec", "YPR"), ("epa", "all"), ("epa", "adj")],
       "DL": [("def", "TOT"), ("def", "TFL"), ("def", "SACKS"), ("def", "QB HUR"), ("def", "PD"), ("int", "INT")],
       "K": [("kick", "FGM"), ("kick", "FGA"), ("kick", "LONG"), ("kick", "XPM"), ("kick", "PTS"), ("kick", "XPA")]}
KPI["TE"] = KPI["WR"]; KPI["LB"] = KPI["DL"]; KPI["DB"] = KPI["DL"]

if __name__ == "__main__":
    careers = collections.defaultdict(list)
    for y in range(2020, 2027):
        path = f"site/players/{y}.json"
        ps = json.load(open(path))
        od = opp_defense(y)
        n_adj = 0
        dropped = 0
        for p in ps:
            e = p["s"].get("epa")
            if not e: continue
            vol = sum((p["s"].get(a) or {}).get(b) or 0 for a, b in (("pass", "ATT"), ("rush", "CAR"), ("rec", "REC")))
            if e.get("allN", 0) < 20 or (vol and e.get("allN", 0) < 0.4 * vol):
                del p["s"]["epa"]; dropped += 1; continue
            t = p["team"]; parts, w = [], 0
            for k in ("pass", "rush"):
                if e.get(k) is not None and e.get(k + "N"):
                    a = e[k] - od[k].get(t, 0.0); e["adj" + k[0].upper()] = round(a, 3)
                    parts.append(a * e[k + "N"]); w += e[k + "N"]
            if w:
                e["adj"] = round(sum(parts) / w, 3); e["adjT"] = round(e["adj"] * w, 1); n_adj += 1
        with open(path, "w") as f:
            f.write("[\n" + ",\n".join(json.dumps(p, separators=(",", ":")) for p in ps) + "\n]\n")
        for p in ps:
            row = [y, p["team"], p["pos"], p["g"]] + [((p["s"].get(a) or {}).get(b)) for a, b in KPI[p["g"]]]
            careers[p["id"]].append(row)
        print(y, "adjusted", n_adj, "players; dropped", dropped, "; schedule effect range pass %.3f..%.3f" % (min(od["pass"].values()), max(od["pass"].values())))
    multi = {pid: rows for pid, rows in careers.items() if len(rows) >= 2}
    json.dump(multi, open("site/players/careers.json", "w"), separators=(",", ":"))
    print("career players", len(multi), "size %.2fMB" % (os.path.getsize("site/players/careers.json") / 1e6))
