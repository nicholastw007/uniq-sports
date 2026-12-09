"""Run the full UNIQ data pipeline: fetch current-season CFBD data, rebuild ratings and the site data.

  CFBD_API_KEY=... python update.py

Steps run in order and the run stops at the first failure. Past seasons are fetched only if their files are
missing (e.g. on a fresh machine or after a CI cache miss); after that, only the current season hits the API.
"""
import os, subprocess, sys, time

import fetch_cfbd as F

PY = sys.executable
CUR = F.CUR
PAST = list(range(F.FIRST, CUR))
PLAYER_FILES = ["Pass", "Rush", "Rec", "Def", "Int", "Kick", "PPA", "Usage", "Rankings"]

STEPS = [
    ("fetch current season", [PY, "fetch_cfbd.py", "--years", str(CUR)]),
    ("build ratings", [PY, "build.py"]),
    ("add market lines", [PY, "add_market.py"]),
    ("apply QB adjustment", [PY, "qb_apply.py"]),
    ("QB-change notes", [PY, "qb_watch.py"]),   # starter-change notes on matchups + meta.qb, shown by the site
    ("tester data", [PY, "tester_data.py"]),
    ("history seasons", [PY, "history_build.py"]),
    ("advanced team stats", [PY, "team_adv.py"]),   # after history_build.py, which rewrites the files it adds to
    ("playoff", [PY, "playoff_build.py"]),          # brackets and title odds; stops the update on a bracket mismatch
    ("bowl games", [PY, "bowls_build.py"]),         # non-playoff bowls on Matchups, with opt-out notes
    ("player stats", [PY, "players_build.py"]),
    ("player careers", [PY, "players_extra.py"]),
    ("pass breakups", [PY, "pbu_build.py"]),        # after players_build/players_extra, which rewrite players files
    ("receiving targets", [PY, "targets_build.py"]),  # after players_build, which rewrites players files
    # add_market.py and tester_data.py derive site/ files and out/uniq_tester.json from out/uniq_cfb_2026.json,
    # which the steps after them keep changing (QB adjustment, conference records, polls, season history).
    # Re-running them publishes the final data; both give the same result when run twice.
    ("publish site files", [PY, "add_market.py"]),
    ("final tester data", [PY, "tester_data.py"]),
    ("publish tester site", [PY, "tester_site.py"]),
]


def missing_past_files():
    want = [f"hist/adv{F.FIRST - 1}.json"]
    for y in PAST:
        want += [f"hist/games{y}.json", f"hist/adv{y}.json", f"hist/lines{y}.json"]
        want += [f"players_raw/{p}{y}.txt" for p in PLAYER_FILES]
        want += [f"pre/Talent{y}.json", f"pre/Returning{y}.json"]
        want += [f"hist/drives{y}.json.gz", f"hist/havoc{y}.json", f"hist/games{y}_post.json", f"hist/lines{y}_post.json"]
        want += [f"hist/plays/{y}w{w:02d}.json.gz" for w in F.completed_weeks(y)]
    return [p for p in want if not os.path.exists(p)]


def run(label, cmd):
    print(f"\n=== {label}: {' '.join(os.path.basename(c) if c == PY else c for c in cmd)}", flush=True)
    t = time.time()
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit(f"\nPIPELINE FAILED at step '{label}' ({' '.join(cmd[1:])}), exit code {r.returncode}. "
                 "Later steps were not run; see the output above.")
    print(f"--- {label} done in {time.time() - t:.0f}s", flush=True)


def main():
    if not os.environ.get("CFBD_API_KEY", "").strip():
        F.load_dotenv()
        if not os.environ.get("CFBD_API_KEY", "").strip():
            sys.exit("PIPELINE FAILED: CFBD_API_KEY is not set.")
    missing = missing_past_files()
    if missing:
        print(f"{len(missing)} past-season data files missing (e.g. {missing[0]}); backfilling {PAST[0]}-{PAST[-1]} once.")
        run("backfill past seasons", [PY, "fetch_cfbd.py", "--years", f"{PAST[0]}-{PAST[-1]}",
                                       "--only", "games", "adv", "lines", "prior", "players", "qb", "pbp"])
    for label, cmd in STEPS:
        run(label, cmd)
    print("\nPipeline complete.")


if __name__ == "__main__":
    main()
