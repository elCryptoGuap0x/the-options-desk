# The Options Desk: public site

Static GitHub Pages site (theoptionsdesk.github.io/the-options-desk): `index.html` renders `feed.json`. Since 2026-11-30 it shows the **paper** trades of the jj-clerk (a separate cloud Claude session that paper-trades SPY/QQQ same-day options). Live real-money trading stopped 10/2. The Weeks rows before then are the closed live record; leave them as they are.

## Who writes what (don't fight the bots)
- `feed.json` is written by two GitHub Actions. **Don't hand-edit it**; change the script that writes the field instead.
  - `paper-tape.yml` → `scripts/paper_feed.py`: tickets, stats, weeks, session (market hours), calendar, captions. It is triggered by a ping from the clerk's branch, by a 10-minute market-hours cron, and by any push that changes the script.
  - `tape.yml` → `scripts/tape_update.py`: the whole market board (crypto from CoinGecko, stocks from Yahoo) plus `board_asof`, news, macro, btc_range, and session/generated_at outside market hours (24/7, every 15 min). `paper-tape.yml` also runs it before `paper_feed.py`.
  - `keeper.yml` writes nothing. GitHub's cron barely fires for this repo, so during market hours it dispatches `paper-tape.yml` every 10 minutes, plus once after the close. Any market-hours paper-tape run starts a keeper if none is running.
  - Both use the `feed-writer` concurrency group. Keep it shared so they never race.
- The clerk's data comes from the private repo `theoptionsdesk/robinhood-agent-private`, branch `claude/jolly-johnson-b9u9wn`, `logs/jj-clerk/` (`option-score.csv`, `option-tickets-DATE.json`, `live_config.py`), read with secret `DESK_TOKEN`. This repo never writes there.
- `index.html`, `logo.svg`, `tape-notes*.html` and `scripts/` are fair game for design and fixes.

## Public-page rules
- Every ticket and stat is labelled **paper**. Never imply real money after 10/2.
- No strategy on the page: no line tags, rule names, stops, targets or reasons a setup was skipped. Show symbol, call/put, times (CT), premium in and out, %, and one plain-English sentence.
- Never invent or "fill in" a ticket. A ticket shows only once the clerk has scored it.
- Keep the disclaimers (entertainment, not advice) in the footer.
- The page must work at phone width (~400px). Most viewers are on phones.

## Working here
- Test a feed change locally: `python3 scripts/paper_feed.py --clerk <dir with the clerk files> --feed /tmp/feed.json --dry-run` (needs `pip install requests` for the tape_update import).
- Push to `main` and Pages redeploys in about a minute. Make big redesigns outside market hours (8:30-3:00 CT, Mon-Fri), and check the live page after a push.
