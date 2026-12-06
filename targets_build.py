"""UNIQ receiving targets from play-by-play, per player, for seasons from TARGETS_FROM (2025) on.

A target is a reception or an incompletion whose play text names the receiver ("pass incomplete short right to
#15 M.Masunas"); interceptions aren't counted. Play-by-play names the receiver on ~99% of 2026 incompletions and
~94% of 2025's (about 5% of 2025 games mostly omit it, so those players' targets run slightly low); before 2025 it
is 19-77%, too incomplete to use. Drops aren't recorded in the play text, so there is no drop stat.
Players missing from CFBD's season receiving stats have no player record, so their targets can't be shown.

Inputs: hist/plays/{Y}w*.json.gz, site/players/{Y}.json
Adds p["s"]["tgt"] to WR/TE/RB players with at least one target:
  n    targets          rec  receptions on those targets     yds  receiving yards on those targets
  ct   catch rate (rec / n)    ypt  yards per target       epa  EPA per target (garbage time removed)
  rz   red zone targets (snapped at or inside the opponent's 20)    d3  3rd-down targets
Run after players_build.py (which rewrites the players files).
"""
import collections, glob, gzip, json, re
import backtest as B
from pbu_build import key

TARGETS_FROM = 2025
SEASONS = [y for y in B.SEASONS + [2026] if y >= TARGETS_FROM]
GROUPS = {"WR", "TE", "RB"}
CATCH = {"Pass Reception", "Passing Touchdown"}
GARBAGE = {2: 38, 3: 28, 4: 22}
# receiver follows "to" (not "thrown to", which precedes a yard line like "ASU45"); 2026 "#15 M.Masunas", 2025 "Isaac Koch"
RECEIVER = re.compile(r"pass (?:complete|incomplete)[^#A-Z]*?(?<!thrown )\bto (?:#\d+ )?([A-Z][\w.'\-]*(?: [A-Z][\w.'\-]*)*)")


# older-style touchdown text puts the receiver first: "Skyler Bell 38 Yd pass from Joe Fagnano (Chris Freeman Kick)"
TD_RECEIVER = re.compile(r"(?:\(\d+:\d+\) )?([A-Z][\w.'\-]*(?: [A-Z][\w.'\-]*)*) \d+ Yd pass from ", re.I)


def receiver(text):
    m = RECEIVER.search(text) or TD_RECEIVER.match(text)
    if not m or not re.search(r"[a-z]", m.group(1)):        # yard lines ("UGA00") have no lowercase letters
        return None
    return m.group(1).rstrip(".")


def season(y):
    s = B.S[y]
    done = {g["id"] for g in s.done}
    path = f"site/players/{y}.json"
    players = json.load(open(path))
    roster = collections.defaultdict(list)                     # (team, first initial + last name) -> ids
    for p in players:
        roster[(p["team"], key(p["name"]))].append(p)
    stat = collections.defaultdict(lambda: {"n": 0, "rec": 0, "yds": 0, "epa": 0.0, "en": 0, "rz": 0, "d3": 0})
    named = matched = ambiguous = 0
    for f in sorted(glob.glob(f"hist/plays/{y}w*.json.gz")):
        with gzip.open(f, "rt") as fh:
            plays = json.load(fh)
        for p in plays:
            if p["gameId"] not in done or p["playType"] not in CATCH | {"Pass Incompletion"}:
                continue
            name = receiver(p.get("playText") or "")
            if not name:
                continue
            named += 1
            cands = roster.get((p["offense"], key(name)), [])
            if len(cands) > 1:                                   # same initial + last name: prefer pass catchers, then exact name
                cands = [c for c in cands if c["g"] in GROUPS] or cands
                if len(cands) > 1:
                    cands = [c for c in cands if c["name"].lower().startswith(name.lower())] or cands
            if len(cands) != 1:
                ambiguous += len(cands) > 1
                continue
            matched += 1
            x = stat[cands[0]["id"]]
            x["n"] += 1
            if p["playType"] in CATCH:
                x["rec"] += 1
                x["yds"] += p.get("yardsGained") or 0
            if (p.get("yardsToGoal") or 100) <= 20:
                x["rz"] += 1
            if p.get("down") == 3:
                x["d3"] += 1
            margin = abs((p.get("offenseScore") or 0) - (p.get("defenseScore") or 0))
            if p.get("ppa") is not None and not (p.get("period") in GARBAGE and margin > GARBAGE[p["period"]]):
                x["epa"] += p["ppa"]; x["en"] += 1
    out = 0
    for p in players:
        x = stat.get(p["id"])
        if p["g"] not in GROUPS or not x:
            p["s"].pop("tgt", None)
            continue
        p["s"]["tgt"] = {"n": x["n"], "rec": x["rec"], "yds": x["yds"], "ct": round(x["rec"] / x["n"], 3),
                         "ypt": round(x["yds"] / x["n"], 2), "epa": round(x["epa"] / x["en"], 3) if x["en"] else None,
                         "rz": x["rz"], "d3": x["d3"]}
        out += 1
    with open(path, "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(p, separators=(",", ":")) for p in players) + "\n]\n")
    print(f"{y}: {named} targets with a named receiver, {matched} matched to a player ({100 * matched / max(1, named):.1f}%, "
          f"{ambiguous} ambiguous); target stats for {out} WR/TE/RB")


if __name__ == "__main__":
    for y in SEASONS:
        season(y)
