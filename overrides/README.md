# Overrides you can edit on GitHub

## `optouts{year}.json`: bowl and playoff opt-outs
A list of players sitting out, shown as a note on their team's game card (Matchups bowl games and Playoff games).
Use the team name exactly as the site shows it; `position` is optional.

```json
[
  {"team": "Texas", "player": "Jane Example", "position": "WR"},
  {"team": "Georgia", "player": "John Example", "position": "CB"}
]
```

The daily update picks up changes on its next run. A team name that doesn't match is reported in the update log
and skipped, and a file with a JSON typo is ignored for that run, so a mistake never stops the update.
Notes only: opt-outs don't change UNIQ's lines.
