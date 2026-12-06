"""Rebuild site_tester/ (tester build with Vegas comparison + feedback) from out/uniq_tester.json and site/.

  site_tester/teams.json   <- teams in out/uniq_tester.json
  site_tester/index.html   <- site_tester/template.html with uniq_tester's meta + upcoming games inlined
  site_tester/seasons/, players/, playoff/   <- copies of the same folders in site/
"""
import json, os, shutil

d = json.load(open("out/uniq_tester.json"))
with open("site_tester/teams.json", "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(t, separators=(",", ":")) for t in d["teams"]) + "\n]\n")

j = json.dumps({"meta": d["meta"], "upcoming": d["upcoming"]}, separators=(",", ":")).replace("</", "<\\/")
s = open("site_tester/template.html").read()
assert "__INLINE__" in s, "site_tester/template.html has no __INLINE__ placeholder"
open("site_tester/index.html", "w").write(s.replace("__INLINE__", j))

for sub in ("seasons", "players", "playoff"):
    shutil.copytree(f"site/{sub}", f"site_tester/{sub}", dirs_exist_ok=True)
    print(f"site_tester/{sub}: {len(os.listdir(f'site_tester/{sub}'))} files")
print(f"site_tester: {len(d['teams'])} teams, {len(d['upcoming'])} upcoming games")
