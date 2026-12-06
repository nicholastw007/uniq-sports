# Playoff seed overrides

Optional. If the committee's rankings data is late, incomplete or the selection rules change, add
`{year}_seeds.json` here listing the bracket's teams in seed order, using the team names the site shows (example: the 2025 field):

```json
{"seeds": ["Indiana", "Ohio State", "Georgia", "Texas Tech", "Oregon", "Ole Miss", "Texas A&M", "Oklahoma", "Alabama", "Miami", "Tulane", "James Madison"]}
```

`playoff_build.py` uses it instead of the rankings, and still checks it against the real playoff games once they're
in the data, stopping with an error on any mismatch.
