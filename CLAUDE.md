# UNIQ Sports: rules for Claude

## Rule 1: don't edit the cron lines in `.github/workflows/update.yml`
Never change the `cron:` lines under `on: schedule:` in `.github/workflows/update.yml`. If a schedule change seems
needed, tell the user what you would change and why, and leave the file as it is.
(The "Check schedule" step also matches those exact cron strings, so they and the step must stay in sync.)

## Rule 2: every new stat label gets a definition in `TIPS`
Whenever you add a stat label anywhere on the site (leaderboard column, table header, season line, figure caption,
stat group), add its definition to the `TIPS` object in **both** `site/template.html` and `site_tester/template.html`,
keyed by the exact label text shown. The explainer system (`annotate()` / `tipFor()`) attaches `TIPS` entries to
labels automatically. Write definitions in plain language: what the stat counts, and which direction is better.
