"""UNIQ Playoff: bracket, game cards and title odds for every season, from the format files in formats/.

Writes site/playoff/{year}.json for 2020 on, and the current season's summary to out/uniq_cfb_2026.json meta["playoff"]
(which the site uses to show or hide the Playoff tab). Run after history_build.py and team_adv.py.

Seeds: the committee's final rankings (CFBD /rankings, "Playoff Committee Rankings") plus the season's selection rule
from the format file (automatic bids for the highest-ranked conference champions, byes). An optional override,
playoff/{year}_seeds.json, lists the teams in seed order instead. Candidate rankings releases are tried newest
regular-season first, then postseason ones; once real playoff games are in the data (hist/games{year}_post.json), the
first candidate whose bracket matches every real playoff game is used. If none match, the build stops with an error
rather than show a wrong bracket. If the field can't be decided (e.g. the fifth automatic bid goes to a champion the
committee didn't rank, and no playoff games are out yet), the season stays hidden until games or an override arrive.

Title odds: 10,000 simulations of the remaining bracket; each game's win chance comes from the UNIQ line (power gap,
plus home field for campus games) with the model's usual spread of outcomes. Finished games use the real result.
"""
import collections, glob, json, os, sys
import numpy as np
from scipy.special import ndtr
import backtest as B
import history_build as HB

FIRST, CUR = 2020, 2026
SIMS = 10000
OPTOUTS = {}          # team -> opt-out notes for the season being built (overrides/optouts{year}.json)
PLAYOFF_NOTE = ("playoff", "cfp", "national championship")


class Mismatch(Exception):
    """The bracket built from rankings disagrees with the real playoff games."""


class Unresolved(Exception):
    """The field can't be decided from the data yet."""


def load_rows(path):
    if not os.path.exists(path):
        return []
    t = open(path).read().strip()
    return json.loads(t) if t.startswith("[") else [json.loads(l) for l in t.splitlines() if l.strip()]


def season_format(y):
    smap = json.load(open("formats/seasons.json"))
    start = max(int(k) for k in smap if k.isdigit() and int(k) <= y)
    cfg = smap[str(start)]
    fmt = json.load(open(f"formats/{cfg['format']}.json"))
    return fmt, cfg["selection"], fmt["selection"][cfg["selection"]]


def releases(y, s):
    """Committee rankings releases that come after the conference title games: newest regular-season first, then postseason."""
    rows = load_rows(f"players_raw/Rankings{y}.txt")
    title_weeks = [g["week"] for g in s.g if g["id"] in HB.title_ids(s)]
    last_week = max(title_weeks) if title_weeks else max(g["week"] for g in s.g)
    out = []
    for w in rows:
        poll = next((p for p in w["polls"] if p["poll"] == "Playoff Committee Rankings"), None)
        if not poll or (w["seasonType"] == "regular" and w["week"] <= last_week):
            continue
        order = [r["school"] for r in sorted(poll["ranks"], key=lambda r: r["rank"])]
        out.append((w["seasonType"] != "regular", -w["week"], f"CFP rankings ({w['seasonType']} week {w['week']})", order))
    return [(label, order) for _, _, label, order in sorted(out)]


def playoff_games(y):
    games = [g for g in load_rows(f"hist/games{y}_post.json")
             if any(k in (g.get("notes") or "").lower() for k in PLAYOFF_NOTE) and g.get("homeTeam") and g.get("awayTeam")]
    return games


def select(order, champs, fmt, rule, present):
    """Seeds from a ranking order and the selection rule. present = teams in real playoff games (may be empty)."""
    n, k = fmt["teams"], rule["autoBids"]
    rank = {t: i for i, t in enumerate(order)}
    ranked = sorted((t for t in champs if t in rank), key=rank.get)
    auto = ranked[:k]
    if len(auto) < k:                                            # a guaranteed spot goes to a champion the committee didn't rank
        unranked = sorted(t for t in champs if t not in rank)
        known = [t for t in unranked if t in present]
        if len(known) < k - len(auto):
            raise Unresolved(f"only {len(auto)} conference champions are ranked; the next automatic bid goes to one of "
                             f"{', '.join(unranked)}, which the published rankings can't order. Waiting for the playoff "
                             f"games or a seeds override in playoff/.")
        auto += known[:k - len(auto)]
    field = auto + [t for t in order if t not in auto][:n - len(auto)]
    if len(field) < n:
        raise Unresolved(f"rankings list only {len(field)} eligible teams for a {n}-team field")
    key = lambda t: rank.get(t, len(order))
    field.sort(key=key)
    if rule.get("byeChampions"):
        byes = sorted((t for t in field if t in champs), key=key)[:fmt["byes"]]
        return byes + [t for t in field if t not in byes]
    return field


def bracket(fmt, seeds, games):
    """Fill every slot from seeds and real results. Raises Mismatch if a real playoff game has no slot."""
    by_pair = {frozenset((g["homeTeam"], g["awayTeam"])): g for g in games}
    used, slots = set(), {}
    for spec in sorted(fmt["games"], key=lambda g: g["round"]):
        teams = []
        for side in (spec["a"], spec["b"]):
            if "seed" in side:
                teams.append(seeds[side["seed"] - 1])
            else:
                teams.append((slots[side["winner"]].get("result") or {}).get("winner"))
        slot = {"id": spec["id"], "round": spec["round"], "site": spec["site"], "a": teams[0], "b": teams[1],
                "from": [spec["a"].get("winner"), spec["b"].get("winner")], "game": None, "result": None}
        if all(teams):
            g = by_pair.get(frozenset(teams))
            if g:
                if spec["site"] == "higher seed" and not g.get("neutralSite") and g["homeTeam"] != teams[0 if seeds.index(teams[0]) < seeds.index(teams[1]) else 1]:
                    raise Mismatch(f"{spec['id']}: {g['homeTeam']} hosted {g['awayTeam']}, but the better seed should host")
                used.add(g["id"]); slot["game"] = g
                if g.get("completed") and g.get("homePoints") is not None:
                    hw = g["homePoints"] > g["awayPoints"]
                    slot["result"] = {"home": g["homeTeam"], "away": g["awayTeam"], "homePoints": g["homePoints"],
                                      "awayPoints": g["awayPoints"], "winner": g["homeTeam"] if hw else g["awayTeam"]}
        slots[spec["id"]] = slot
    extra = [g for g in games if g["id"] not in used]
    if extra:
        raise Mismatch("real playoff games with no slot in the bracket: " + "; ".join(
            f"{g['awayTeam']} at {g['homeTeam']} ({g.get('notes', '')[:50]})" for g in extra))
    return slots


def market(lines, gid):
    """Median Vegas spread (as home margin), total and moneylines for one game, like add_market.py/tester_data.py."""
    g = next((x for x in lines if x["id"] == gid), None)
    if not g:
        return {}
    ls = g.get("lines") or []
    med = lambda k: float(np.median(v)) if (v := [l[k] for l in ls if l.get(k) is not None]) else None
    out = {}
    sp, ou, hm, am = med("spread"), med("overUnder"), med("homeMoneyline"), med("awayMoneyline")
    if sp is not None: out["mkt"] = round(-sp, 1)
    if ou is not None: out["total"] = ou
    if hm is not None and am is not None:
        imp = lambda o: 100 / (o + 100) if o > 0 else -o / (-o + 100)
        ph, pa = imp(hm), imp(am)
        out["ml"] = [int(hm), int(am)]; out["mktHomeWin"] = round(ph / (ph + pa), 3)
    return out


def card(slot, seed_of, power, hfa, sd, rounds, lines):
    """A game in the Matchups card shape (gameRow), from the UNIQ line and the Vegas line."""
    a, b, g = slot["a"], slot["b"], slot["game"]
    if g:
        home, away, neutral = g["homeTeam"], g["awayTeam"], bool(g.get("neutralSite"))
        date, notes = (g.get("startDate") or "")[:10] or "TBD", g.get("notes") or rounds[slot["round"]]
    else:
        home, away = (a, b) if seed_of[a] < seed_of[b] else (b, a)        # better seed hosts campus games
        neutral = slot["site"] == "neutral"
        date, notes = "TBD", rounds[slot["round"]]
    spread = power[home] - power[away] + (0 if neutral else hfa)
    c = {"home": home, "away": away, "neutral": neutral, "date": date, "notes": f"{notes}",
         "seedHome": seed_of[home], "seedAway": seed_of[away],
         "spread": round(spread, 1), "homeWin": round(float(ndtr(spread / sd)), 3)}
    if g:
        c.update(market(lines, g["id"]))
        if "mkt" in c:
            c["edge"] = round(c["spread"] - c["mkt"], 1)
    c["optouts"] = [o for t in (away, home) for o in OPTOUTS.get(t, [])]
    return c


def simulate(fmt, seeds, slots, power, hfa, sd, upto_round, rng):
    """Chance each seed wins a game in each round, playing results from rounds before upto_round as they happened."""
    n, rounds = len(seeds), len(fmt["rounds"])
    P = np.array([power[t] for t in seeds]); idx = {t: i for i, t in enumerate(seeds)}
    W, wins = {}, np.zeros((n, rounds))
    for spec in sorted(fmt["games"], key=lambda g: g["round"]):
        A, Bt = [np.full(SIMS, side["seed"] - 1) if "seed" in side else W[side["winner"]] for side in (spec["a"], spec["b"])]
        slot = slots[spec["id"]]
        if slot["result"] and spec["round"] < upto_round:
            win = np.full(SIMS, idx[slot["result"]["winner"]])
        else:
            if spec["site"] == "higher seed":
                sign = np.where(A < Bt, 1.0, -1.0)                      # lower index = better seed = home
            else:
                sign = np.zeros(SIMS)
            p = ndtr((P[A] - P[Bt] + hfa * sign) / sd)
            win = np.where(rng.random(SIMS) < p, A, Bt)
        W[spec["id"]] = win
        np.add.at(wins[:, spec["round"]], win, 1)
    return wins / SIMS


def team_stats(v):
    """Card stats: [offense value, offense rank, defense value, defense rank] (opponent-adjusted where the site has it)."""
    m, a, se = v.get("metrics") or {}, v.get("adv") or {}, v.get("season") or {}
    out = {}
    for k in ("ppa", "rush", "pass"):
        if k in m:
            out[k] = [m[k]["offAdj"], m[k]["offAdjRk"], m[k]["defAdj"], m[k]["defAdjRk"]]
    for k in ("sr", "xrun", "xpass", "rzTD", "havoc"):
        if a.get(k):
            out[k] = [a[k][1], a[k][5], a[k][3], a[k][7]]
    if se.get("third") is not None:                               # season totals exist for the current season only
        out["third"] = [round(se["third"] / 100, 4), None, round(se["thirdOpp"] / 100, 4), None]
    if se.get("toMargin") is not None:
        out["to"] = se["toMargin"]
    return out


def season(y):
    s = B.S[y]
    fmt, rule_name, rule = season_format(y)
    rounds = fmt["rounds"]
    if y == CUR:
        d = json.load(open("out/uniq_cfb_2026.json")); teams = d["teams"]; hfa, sd = d["meta"]["hfa"], d["meta"]["sd"]
    else:
        teams = json.load(open(f"site/seasons/{y}.json"))
        meta = json.load(open("out/uniq_cfb_2026.json"))["meta"]
        hfa, sd = (meta.get("seasons") or {}).get(str(y), {}).get("hfa", meta["hfa"]), meta["sd"]
    by = {t["team"]: t for t in teams}
    power = {t: v["power"] for t, v in by.items()}
    _, champs_by_conf = HB.conf_records(s)
    champs = set(champs_by_conf.values())
    games = playoff_games(y)
    present = {t for g in games for t in (g["homeTeam"], g["awayTeam"])}
    lines = load_rows(f"hist/lines{y}_post.json")
    global OPTOUTS
    from bowls_build import load_optouts
    OPTOUTS = load_optouts(y, by)
    base = {"season": y, "format": fmt["name"], "teamsInField": fmt["teams"], "rounds": rounds, "selection": rule_name,
            "selectionNote": rule["note"], "assumed": bool(fmt.get("assumed")), "showUntil": f"{y + 1}-04-01"}

    override = f"playoff/{y}_seeds.json"
    if os.path.exists(override):
        candidates = [(f"override ({override})", None, json.load(open(override))["seeds"])]
    else:
        candidates = [(label, order, None) for label, order in releases(y, s)]
    if not candidates:
        return {**base, "status": "hidden", "reason": "the committee's final rankings aren't in the data yet"}
    errors, chosen = [], None
    for label, order, seeds in candidates:
        try:
            seeds = seeds or select(order, champs, fmt, rule, present)
            if len(seeds) != fmt["teams"] or any(t not in by for t in seeds):
                raise Mismatch(f"seeds must be {fmt['teams']} FBS teams: {seeds}")
            slots = bracket(fmt, seeds, games)
            chosen = (label, order, seeds, slots); break
        except (Mismatch, Unresolved) as e:
            errors.append((label, e))
    if not chosen:
        if games or any(isinstance(e, Mismatch) for _, e in errors):
            raise Mismatch(f"{y}: no seeding matches the real playoff games: " + " | ".join(f"{l}: {e}" for l, e in errors))
        return {**base, "status": "hidden", "reason": str(errors[0][1]).replace("playoff/.", f"playoff/{y}_seeds.json.")}
    label, order, seeds, slots = chosen
    seed_of = {t: i + 1 for i, t in enumerate(seeds)}
    rank = {t: i + 1 for i, t in enumerate(order)} if order else {}

    done_rounds = 0
    while done_rounds < len(rounds) and all(sl["result"] for sl in slots.values() if sl["round"] == done_rounds):
        done_rounds += 1
    final = slots["F"]
    champion = (final["result"] or {}).get("winner")
    status = "complete" if champion else ("in_progress" if any(sl["result"] for sl in slots.values()) else "bracket")

    rng = np.random.default_rng(y)
    stages = [("Selection Day", 0)] + [(f"After {rounds[r].lower()}", r + 1) for r in range(done_rounds)]
    snaps = [simulate(fmt, seeds, slots, power, hfa, sd, upto, rng) for _, upto in stages]
    now = snaps[-1]
    byes = fmt.get("byes", 0)
    odds = []
    for i, t in enumerate(seeds):
        odds.append({"team": t, "seed": i + 1,
                     "win": [None if (r == 0 and i < byes) else round(float(now[i, r]), 4) for r in range(len(rounds))],
                     "title": round(float(now[i, -1]), 4), "titleStart": round(float(snaps[0][i, -1]), 4),
                     "history": [round(float(sn[i, -1]), 4) for sn in snaps]})
    odds.sort(key=lambda o: (-o["title"], o["seed"]))

    out_slots = []
    for spec in fmt["games"]:
        sl = slots[spec["id"]]
        c = card(sl, seed_of, power, hfa, sd, rounds, lines) if sl["a"] and sl["b"] else None
        g = sl["game"]
        out_slots.append({"id": sl["id"], "round": sl["round"], "site": sl["site"],
                          "a": sl["a"], "b": sl["b"], "seedA": seed_of.get(sl["a"]), "seedB": seed_of.get(sl["b"]),
                          "from": sl["from"], "gameId": g["id"] if g else None,
                          "date": (g.get("startDate") or "")[:10] if g else None, "start": g.get("startDate") if g else None,
                          "venue": g.get("venue") if g else None,
                          "notes": g.get("notes") if g else None, "result": sl["result"], "card": c})
    dates = sorted(x["date"] for x in out_slots if x["date"])
    left = len(seeds) - sum(1 for sl in slots.values() if sl["result"])
    fav = odds[0]
    if status == "complete":
        headline = f"{champion} wins the national title"
    elif status == "bracket":
        headline = f"Bracket set: {fav['team']} is UNIQ's favorite at {round(100 * fav['title'])}%"
    else:
        name = rounds[done_rounds] + ("s" if rounds[done_rounds].endswith("final") else "")    # Quarterfinals, Semifinals
        headline = f"{name}: {left} teams left"
    tinfo = {}
    for t in seeds:
        v = by[t]
        tinfo[t] = {"seed": seed_of[t], "rank": rank.get(t), "champion": t in champs, "conf": v.get("conf"),
                    "abbr": v.get("abbr"), "color": v.get("color"), "alt": v.get("alt"),
                    "power": v["power"], "powerRk": v.get("powerRk"), "off": v.get("off"), "offRk": v.get("offRk"),
                    "def": v.get("def"), "defRk": v.get("defRk"), "sos": v.get("sos"), "sosRk": v.get("sosRk"),
                    "w": v.get("w"), "l": v.get("l"), "stats": team_stats(v)}
    return {**base, "status": status, "seedsSource": label, "verified": bool(games),
            "seeds": seeds, "teams": tinfo, "slots": out_slots, "champion": champion, "headline": headline,
            "firstGame": dates[0] if dates else None, "finalGame": ((final["game"] or {}).get("startDate") or "")[:10] or None,
            "stages": [lbl for lbl, _ in stages], "currentRound": rounds[done_rounds] if done_rounds < len(rounds) else None,
            "odds": {"rounds": rounds, "sims": SIMS, "teams": odds}}


def is_live(data, today):
    """The Playoff tab rule: the season has a seeded bracket and today (YYYY-MM-DD) is before April 1 of the next year."""
    return bool(data) and data.get("status") not in (None, "hidden") and today < data["showUntil"]


def main():
    os.makedirs("site/playoff", exist_ok=True)
    failed, summary, history = [], None, []
    for y in range(FIRST, CUR + 1):
        try:
            data = season(y)
        except Mismatch as e:
            failed.append(str(e)); print(f"{y}: BRACKET MISMATCH, not written: {e}", file=sys.stderr); continue
        with open(f"site/playoff/{y}.json", "w") as f:
            json.dump(data, f, separators=(",", ":"))
        if data["status"] == "hidden":
            print(f"{y}: hidden ({data['reason']})")
        else:
            print(f"{y}: {data['status']}, {data['format']}, seeds from {data['seedsSource']}, "
                  f"{'checked against real games' if data['verified'] else 'not yet checkable (no playoff games in the data)'}; "
                  f"champion {data['champion'] or '-'}; {data['headline']}")
        if data["status"] != "hidden":
            history.append(y)
        if y == CUR:
            summary = {k: data.get(k) for k in ("season", "status", "showUntil", "headline", "firstGame", "finalGame", "champion", "currentRound")}
            summary["schedule"] = [{"start": x["start"], "away": (x["card"] or {}).get("away"), "home": (x["card"] or {}).get("home"),
                                    "round": data["rounds"][x["round"]]} for x in data.get("slots", []) if x.get("start")]
    d = json.load(open("out/uniq_cfb_2026.json"))
    d["meta"]["playoff"] = {**(summary or {}), "history": history}
    json.dump(d, open("out/uniq_cfb_2026.json", "w"), separators=(",", ":"))
    if failed:
        sys.exit("playoff_build: " + " || ".join(failed))


if __name__ == "__main__":
    main()
