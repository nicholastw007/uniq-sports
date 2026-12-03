"""UNIQ Stats: player season data, position groups and poll ranks for 2020-2026."""
import json, os, collections
import backtest as B

RAW = "players_raw"
CATS = {"Pass": "pass", "Rush": "rush", "Rec": "rec", "Def": "def", "Int": "int", "Kick": "kick"}
GROUP = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE",
         "DL": "DL", "DE": "DL", "DT": "DL", "NT": "DL", "EDGE": "DL",
         "LB": "LB", "OLB": "LB", "ILB": "LB", "MLB": "LB",
         "DB": "DB", "CB": "DB", "S": "DB", "SAF": "DB", "FS": "DB", "SS": "DB",
         "PK": "K", "K": "K"}
KEEP = {"QB": ("pass", "ATT", 20), "RB": ("rush", "CAR", 15), "WR": ("rec", "REC", 5), "TE": ("rec", "REC", 5),
        "DL": ("def", "TOT", 8), "LB": ("def", "TOT", 10), "DB": ("def", "TOT", 10), "K": ("kick", "FGA", 3)}

def lines(path):
    if not os.path.exists(path): return []
    t = open(path).read().strip()
    if t.startswith("["): return json.loads(t)
    return [json.loads(l) for l in t.splitlines() if l.strip()]

def num(v):
    try:
        f = float(v); return int(f) if f.is_integer() else round(f, 3)
    except (TypeError, ValueError):
        return None

def build(y):
    fbs = B.S[y].fbs
    P = {}
    for pref, key in CATS.items():
        for r in lines(f"{RAW}/{pref}{y}.txt"):
            if r["team"] not in fbs: continue
            pid = str(r["playerId"])
            p = P.setdefault(pid, {"id": pid, "name": r["player"], "team": r["team"], "pos": r["position"], "s": {}})
            v = num(r["stat"])
            if v is not None: p["s"].setdefault(key, {})[r["statType"]] = v
    for r in lines(f"{RAW}/PPA{y}.txt"):
        pid = str(r["id"])
        if pid not in P and r["team"] in fbs:
            P[pid] = {"id": pid, "name": r["name"], "team": r["team"], "pos": r["position"], "s": {}}
        if pid not in P: continue
        tot, avg = r.get("totalPPA") or {}, r.get("averagePPA") or {}
        e = {}
        for k in ("all", "pass", "rush"):
            if avg.get(k) not in (None, 0) and tot.get(k) is not None:
                e[k] = round(avg[k], 3); e[k + "T"] = round(tot[k], 1); e[k + "N"] = int(round(tot[k] / avg[k]))
        if e: P[pid]["s"]["epa"] = e
    for r in lines(f"{RAW}/Usage{y}.txt"):
        pid = str(r["id"])
        if pid in P and r.get("usage"):
            u = r["usage"]; P[pid]["s"]["use"] = {k: round(u[k], 3) for k in ("overall", "pass", "rush") if u.get(k) is not None}
    out = []
    for p in P.values():
        g = GROUP.get(p["pos"])
        if not g: continue
        cat, stat, floor = KEEP[g]
        if (p["s"].get(cat, {}).get(stat) or 0) < floor: continue
        p["g"] = g
        out.append(p)
    return out

def polls(y):
    wk = [w for w in lines(f"{RAW}/Rankings{y}.txt") if w.get("seasonType") == "regular"]
    if not wk: return {}, None
    last = max(wk, key=lambda w: w["week"])
    m = collections.defaultdict(dict)
    for p in last["polls"]:
        key = {"AP Top 25": "ap", "Coaches Poll": "coaches", "Playoff Committee Rankings": "cfp"}.get(p["poll"])
        if not key: continue
        for r in p["ranks"]: m[r["school"]][key] = r["rank"]
    return m, last["week"]

if __name__ == "__main__":
    os.makedirs("site/players", exist_ok=True)
    pollweek = {}
    for y in range(2020, 2027):
        ps = build(y)
        with open(f"site/players/{y}.json", "w") as f:
            f.write("[\n" + ",\n".join(json.dumps(p, separators=(",", ":")) for p in ps) + "\n]\n")
        m, wk = polls(y); pollweek[y] = wk
        path = "out/uniq_cfb_2026.json" if y == 2026 else f"site/seasons/{y}.json"
        if y == 2026:
            d = json.load(open(path)); teams = d["teams"]
        else:
            teams = json.load(open(path))
        for t in teams:
            r = m.get(t["team"], {})
            for k in ("ap", "coaches", "cfp"):
                if r.get(k): t[k + "Rk"] = r[k]
                else: t.pop(k + "Rk", None)
        if y == 2026:
            d["meta"]["pollWeek"] = {str(k): v for k, v in pollweek.items()}
            json.dump(d, open(path, "w"), separators=(",", ":"))
        else:
            with open(path, "w") as f:
                f.write("[\n" + ",\n".join(json.dumps(t, separators=(",", ":")) for t in teams) + "\n]\n")
        g = collections.Counter(p["g"] for p in ps)
        print(y, len(ps), dict(g), "poll week", wk, "ranked teams", len(m), "size %.2fMB" % (os.path.getsize(f"site/players/{y}.json") / 1e6))
    d = json.load(open("out/uniq_cfb_2026.json")); d["meta"]["pollWeek"] = {str(k): v for k, v in pollweek.items()}
    json.dump(d, open("out/uniq_cfb_2026.json", "w"), separators=(",", ":"))
