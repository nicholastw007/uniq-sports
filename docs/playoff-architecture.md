# UNIQ Playoff — Architecture

Dec 6, 2026 · Living copy: https://claude.ai/artifact/XpKdFfg5LvRkncgLFpG6pN (this file is a snapshot for Claude Code)

UNIQ Playoff is a separate section that appears on Selection Day, follows the bracket game by game with UNIQ analysis and title odds, crowns the champion, and hides again on April 1. The bracket is defined as data, so the 12-team field this season and the 24-team field from 2027 use the same code.

## How it behaves

The section's state comes from the data and the date alone, so it switches on and off by itself with no one editing the site.

1. **Hidden** (April 1 until Selection Day). No Playoff tab. The 2026 season's Selection Day was Dec 6; from 2027 it moves to the Sunday after Thanksgiving (Nov 28, 2027).
2. **Bracket released.** The first daily update after the committee's final rankings finds a full seeded field. The Playoff tab appears, with every first-round game previewed and title odds for all teams.
3. **In progress.** Each update records results, moves winners into their next slot, re-runs title odds and previews the next round's games as soon as both teams are known.
4. **Champion.** After the title game, the page leads with the champion, the final bracket and how UNIQ's preseason and pre-playoff odds compared with what happened.
5. **Hidden again on April 1.** The tab disappears; the finished bracket stays reachable in History for that season.

The rule in code: show the tab if the current season has a seeded bracket and today is before April 1 of the following year. Past seasons' brackets always show in History.

## Formats as data

Nothing in the page code assumes 12 teams: each format is a small file listing its rounds, its games and which game feeds which, and the page draws whatever the file describes.

| Format | Seasons | Games | Rounds | Byes and hosts |
| --- | --- | --- | --- | --- |
| 24 teams | 2027–2031 | 23 | First round, second round, quarterfinal, semifinal, final | Seeds 1–8 bye, then host second round on campus; seeds 9–16 host 17–24 in the first round ([NCAA.com](https://www.ncaa.com/news/football/article/2026-11-11/everything-know-about-24-team-college-football-playoff-bracket)) |
| 12 teams | 2024–2026 | 11 | First round, quarterfinal, semifinal, final | Seeds 1–4 bye; 5–8 host 9–12; later rounds at bowl sites, no re-seeding ([CFP](https://collegefootballplayoff.com/sports/2024/5/29/12-team-format.aspx)) |
| 4 teams | 2020–2023 | 3 | Semifinal, final | None; all neutral sites |

One format file per bracket size, in `formats/cfp{N}.json`, plus a season map (`2024: cfp12`, `2027: cfp24`). A new size (16, 32) means one new file and one line in the map.

```json
{
  "teams": 12,
  "rounds": ["First round", "Quarterfinal", "Semifinal", "National championship"],
  "games": [
    {"id": "R1-1", "round": 0, "a": {"seed": 8}, "b": {"seed": 9},  "site": "higher seed"},
    {"id": "QF-1", "round": 1, "a": {"seed": 1}, "b": {"winner": "R1-1"}, "site": "neutral"},
    {"id": "SF-1", "round": 2, "a": {"winner": "QF-1"}, "b": {"winner": "QF-4"}, "site": "neutral"},
    {"id": "F",    "round": 3, "a": {"winner": "SF-1"}, "b": {"winner": "SF-2"}, "site": "neutral"}
  ]
}
```

The 24-team second-round pairings (which first-round winner meets which top-8 seed) aren't in the sources checked so far. The file should hold the CFP's published bracket once it's out; until then use the standard 1 vs 16/17 pattern and mark it as assumed.

## Data and pipeline

One new script, `playoff_build.py`, runs in the daily update after the ratings and writes one file per season, `site/playoff/{year}.json`, for both sites.

**Where each piece comes from**

| Piece | Source | Notes |
| --- | --- | --- |
| Seeds | CFP committee's final rankings (CFBD `/rankings`) plus the season's selection rules in the format file | Checked against the actual first-round games; a mismatch stops the build rather than showing a wrong bracket |
| Seed override | `playoff/{year}_seeds.json`, one team per seed | Optional. You can type the committee's seeds on GitHub if the rankings data is late or the rules change |
| Games, dates, sites, scores | CFBD postseason games (`hist/games{year}_post.json`), already fetched | Matched to bracket slots by the two teams |
| Vegas lines and moneylines | `hist/lines{year}_post.json`, already fetched | Same UNIQ vs Vegas treatment as Matchups |
| Ratings, stats, QB notes | The existing build (power, off/def, advanced stats, QB watch) | No new model |

**What the season file holds:** status (`hidden`, `bracket`, `in_progress`, `complete`), format name, seeds, every slot with its teams (or "Winner of R1-1"), site, date, result, the matchup analysis below, title odds by round for every team, the champion, and the update time.

**Past seasons:** the same script builds 2020–2025 from data already downloaded (four-team and 12-team formats), which fills History and doubles as the test set.

**Daily update window.** The scheduled runs stop Jan 20, but this season's title game is Jan 25, 2027 in Las Vegas ([CFP](https://collegefootballplayoff.com/sports/2024/5/29/12-team-format.aspx)). The window needs to run through about Jan 27. From 2027 the season ends the weekend after Thanksgiving and the first round starts the first full week of December, so the window should start around Nov 28.

## Matchup analysis

Each playoff game gets a card built from the existing Matchups card, plus a stat comparison and a short written read, so every number on it already has an explainer.

- **Header:** seeds, teams in team colors (the white-away rule for similar colors applies), round, date, site. Campus games get UNIQ's home-field points; bowl sites are neutral.
- **UNIQ vs Vegas:** line, win chance and total side by side, with the existing disclaimer.
- **Key stats, side by side:** UNIQ Power, offense and defense (opponent-adjusted), EPA/play, success rate, explosive plays for and allowed, red zone TD %, 3rd-down rate, havoc, turnover margin, strength of schedule. Bars use team colors, and the better side is bold, like player compare.
- **Where it's decided:** the two or three biggest gaps between one team's offense and the other's defense, in plain words (e.g. "Georgia's run defense ranks 4th; Texas runs on 58% of downs").
- **QB and availability:** the QB-watch note when a starter changed, and opt-out or injury notes once availability reports are parsed.
- **Path:** each team's playoff results so far and the opponents still possible.
- **After the game:** final score, whether UNIQ and Vegas picked the winner, and how far each line missed.

The written read is generated from the numbers by fixed rules, not typed by hand, so it updates with every data run.

## Title odds

UNIQ simulates the rest of the bracket 10,000 times after every update, the same way it already projects the regular season, giving each team's chance of reaching each round and winning it all.

- **Each game:** win chance from the UNIQ line (power gap, plus home field for campus games, neutral for bowl sites) with the existing spread of outcomes (typical miss of 15 points).
- **Each simulation** plays the bracket round by round from the format file, so it works for any size; finished games use the real result.
- **Shown as** a sortable table: team, seed, chance to win each round, chance to win the title, and how that chance has moved since Selection Day. A small line per team shows its title chance after each round.
- **Accuracy record:** once the playoff ends, the table is kept with the result, so over the years UNIQ can show how well-calibrated its playoff odds are.

Running time is about a second for 24 teams, so it fits in the daily update with no extra API calls.

## Page design

The page is a bracket on top, title odds beside or below it, and game cards on tap, all laid out from the format file.

- **Nav and link:** a "Playoff" tab between Matchups and Conferences, only while the section is live; the page lives at `#playoff`, and past seasons at `#y2025-playoff` through the season picker.
- **Top of page:** status headline that changes with the stage: "Bracket set: Georgia is UNIQ's favorite at 24%", then "Quarterfinals: 8 teams left", then "Ohio State wins the national title" with the champion in team colors.
- **Bracket on a computer:** one column per round, games as small boxes (seed, team, score or UNIQ win chance), lines joining each game to the one it feeds. Bye teams enter at their first game. With 24 teams that's five columns, split into two halves meeting at the final, so it fits a laptop screen.
- **Bracket on a phone:** round tabs (First round, Second round, …) showing that round's games as a list, with the round in progress selected by default. A full bracket doesn't fit a phone screen at any size, and round tabs work the same for 4, 12 or 24 teams.
- **Tap a game** to open its card (the matchup analysis above); tap a team to go to its team page.
- **Stat labels** use the existing explainer system; new labels (seed, title chance, round chance) get `TIPS` entries.

**Playoff banner and tab.** While the playoff is on, it's announced across the whole app and the Playoff tab stands out from the rest of the nav, so it reads as a limited-time event.

- **Banner at the top of every page**, replacing the usual one. Its wording follows the stage, with dates taken from the postseason schedule (first game to title game):
  - Bracket set: "The Playoff field is set · Dec 18 – Jan 25 · See the bracket"
  - Under way: "The Playoff is on · Dec 18 – Jan 25 · Quarterfinals this week"
  - Game day: "Playoff game today: Ohio State vs Oregon, 7:30 pm"
  - Finished: "Ohio State are national champions", shown for about two weeks, then the normal banner returns.
- **Tab that pops:** filled in an accent color instead of plain text, with a small "LIVE" dot on game days and a soft glow when it first appears. People who've turned on reduced motion on their device get the color without the glow.
- **Same switch as the section:** the banner and highlight appear on Selection Day and disappear with the tab on April 1, using the same rule, so they can't drift out of sync.
- **Tapping the banner** opens the Playoff page.

## Build plan and testing

Build it in four steps, so the 12-team bracket is live before the first round on Dec 18.

1. **Format files and `playoff_build.py`**, tested on 2020–2025: every past bracket rebuilt from data must match the real one, champions included.
2. **2026 bracket live:** seeds from today's final rankings, first-round cards with UNIQ vs Vegas, title odds. Target: before Dec 18.
3. **Page and History:** desktop bracket, phone round tabs, past seasons in the season picker.
4. **24-team test:** a made-up 24-team field (e.g. the final 2026 top 24) run through the 24-team file and checked on a phone and a laptop, so 2027 needs no new code.

Testing checks for each season: the right teams in each slot, winners advancing correctly, title odds summing to 100%, the tab hidden on April 1 and shown on Selection Day (by setting the date in a test).

**Paste into Claude Code:**

```markdown
Pull the latest from main. Build the UNIQ Playoff section described in the "UNIQ Playoff — Architecture" doc (docs/playoff-architecture.md).
Start with steps 1 and 2: format files formats/cfp4.json, cfp12.json, cfp24.json and a season map; playoff_build.py writing
site/playoff/{year}.json (and site_tester) from CFP final rankings, postseason games and lines, with an optional
playoff/{year}_seeds.json override; validate seeds against the actual first-round games and fail loudly on a mismatch.
Rebuild 2020-2025 and confirm every bracket and champion matches reality. Add it to update.py. Then the page (#playoff tab,
shown only while the current season has a seeded bracket and before April 1), bracket columns on desktop, round tabs on phones,
game cards reusing the Matchups card plus key stats, and 10,000-run title odds. While the section is live, replace the top
banner on every page with the playoff banner (stage wording and the first-to-final date range from the postseason schedule,
game-day line, champion line for two weeks) and highlight the Playoff tab (accent fill, LIVE dot on game days, glow that
respects prefers-reduced-motion). Add TIPS entries for every new label.
Don't edit the cron lines; tell me the exact edit needed to run daily through Jan 27.
```

## Open questions

- **Daily window:** extend the scheduled runs to Jan 27 this season, and to about Nov 28 – Jan 27 from 2027. The cron change is yours to commit (it's the rule in the repo's instructions); the backup scheduled task already runs daily through Jan 27.
- **24-team second-round pairings:** confirm against the CFP's published bracket once it's out.
- **Conference champions from 2027:** the 24-team format drops conference title games, so History's champion detection (which looks for title games) needs a new rule: whoever the conference names, or its standings with tiebreakers.
- **Bowls outside the playoff:** keep them on Matchups, or add a "Bowls" tab inside the Playoff section?
- **Opt-outs:** bowl and playoff opt-outs move lines more than anything UNIQ sees today; the availability-report work on the roadmap matters most here.
- **Banner wording and accent color:** pick the color, and decide how long the champion banner stays (two weeks proposed).

## Pick 'Em mode (added Dec 7, 2026)

A "Make your picks" button on the bracket turns on pick mode: tap a team to send it to the next round, tap again to undo.

- Every matchup a pick creates gets a theoretical card: UNIQ line from the power ratings (plus home field when the higher seed hosts), win chance, key stats and "where it's decided". Marked "theoretical"; no Vegas line or QB adjustment.
- Title odds re-run 10,000 times in the browser with picked games counted as won; the headline keeps UNIQ's real odds.
- Picks are saved per season in the browser (localStorage), real results override picks, and picks that no longer fit (an upstream pick changed) are dropped. "Clear my picks" resets.
- Code: poApply (picks into the bracket), poTheo (line for any two teams), poSimOdds, poPickTeam in the templates.
- Share links (Dec 9): "Share my bracket" copies (or opens the phone's share sheet for) a link like `?picks=2026:900c000c000#playoff`, one character per slot in bracket order (0 = no pick, otherwise the picked team's seed in base 36). Opening it shows that bracket with "Save as my picks" / "Back to my bracket"; it never overwrites the viewer's own picks unless they save. Code: poReadShared, poEncode.
