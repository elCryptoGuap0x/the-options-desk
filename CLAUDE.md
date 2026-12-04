# The Options Desk: public site

Static GitHub Pages site (theoptionsdesk.github.io/the-options-desk): `index.html` renders `feed.json`. Since 2026-12-03 it shows the **real** trades of the agentic account (Robinhood account "MCP"), read from `data/trades.jsonl`. The paper-clerk weeks (11/30–12/2) were dropped. The Weeks rows before 10/2 are the closed record of an earlier real-money system; leave them as they are.

## Who writes what (don't fight the bots)
- `feed.json` is written by two GitHub Actions. **Don't hand-edit it**; change the script that writes the field instead.
  - `desk-tape.yml` → `scripts/live_feed.py`: tickets, stats, weeks, session (market hours), calendar, captions. Triggered by a push that changes `data/trades.jsonl`, by `keeper.yml` every 10 minutes in market hours, and by any push that changes the script. `scripts/paper_feed.py` is no longer run; `live_feed.py` imports helpers from it.
  - `desk-tape.yml` → `scripts/desk_tracker.py`: `desk_tracker` (the Desk tracker section): the clerk's 11-ticker board with ▲/■/▼ vs VWAP (prior close before the open), SPY/QQQ key levels (premarket and prior-day high/low/close) and 0DTE open interest, from the clerk's `logs/jj-clerk/state/` files on `claude/jolly-johnson-b9u9wn` (the RH-Agentic-Backup session commits them every 5 minutes; its trading is retired as of 12/3). The clerk's and the user's alert lines (`lines-*.json`, `alerts-*.json`) are never checked out or published.
  - `desk-tape.yml` → `scripts/desk_notes.py`: `desk_notes` (the Desk notes section): a short event timeline computed from the same clerk bars (open, SPY/QQQ key-level breaks held 3 closes or failed once, VWAP side changes, new highs/lows at most hourly, hourly leader breadth, the close). Mechanical, ~10-25 notes a day; never reads alert lines.
  - `tape.yml` → `scripts/tape_update.py`: the whole market board (crypto from CoinGecko, stocks from Yahoo) plus `board_asof`, news (newest first across the Fed, Cboe, CoinDesk and CNBC Top News feeds, at most 4 per feed, age-gated), macro, btc_range, and session/generated_at outside market hours (24/7, every 15 min via the keeper). `desk-tape.yml` also runs it before `live_feed.py`.
  - `keeper.yml` writes nothing. GitHub's cron barely fires for this repo, so it runs around the clock: during market hours it dispatches `desk-tape.yml` every 10 minutes (plus once after the close), and at all other times, weekends included, `tape.yml` every 15 minutes. Any desk-tape or tape run starts a keeper if none is running.
  - Both use the `feed-writer` concurrency group. Keep it shared so they never race.
- The trade log is `data/trades.jsonl` in this repo (format in the `live_feed.py` docstring: one `open` and one `close` line per trade). It is built from the agentic account's ("MCP") Robinhood fills by `scripts/rh_orders_to_log.py`: a Claude session with the Robinhood connector saves `get_option_orders` JSON for that account and runs it. Fills are paired per contract and averaged; only times and per-share premiums are written (this repo is public): never contract counts, dollars, order ids or account numbers. Trades so far are placed by the user by hand. **Sync on request (12/4):** the user says "sync" after a trade; a Claude session with the Robinhood connector rebuilds the log from main and pushes it to the `trades-sync` branch (a mailbox branch; only `data/trades.jsonl` is taken from it). `trades-sync.yml` checks it with `scripts/check_trade_log.py` (allowed keys only, no rows lost, premium 0 only for `"how": "expired"`), copies it to main and dispatches `desk-tape.yml`. (An hourly routine was tried and dropped the same day.) Setting repo variables `LIVE_LOG_REPO` / `LIVE_LOG_REF` / `LIVE_LOG_PATH` points the site at a log in another repo instead (read with `DESK_TOKEN`).
- The calendar still comes from the old clerk's `live_config.py` on `claude/jolly-johnson-b9u9wn`. This repo never writes to the private repo.
- `index.html`, `logo.svg`, `tape-notes*.html` and `scripts/` are fair game for design and fixes.

## Public-page rules
- Trades are real money. Show **percent only**: never publish quantity, dollar P&L, account value or position size (the September weeks' $ figures are the existing closed record).
- No strategy on the page: no line tags, rule names, stops, targets or reasons a setup was skipped. Show symbol, call/put, times (CT), premium in and out, %, and one plain-English sentence.
- Never invent or "fill in" a ticket. A ticket shows only once the log has both its open and close fill (or a broker-confirmed expiry, `"how": "expired"`, premium 0). Never publish the agent's own notes or reasons.
- Keep the disclaimers (entertainment, not advice) in the footer.
- The page must work at phone width (~400px). Most viewers are on phones.

## Working here
- Test a feed change locally: `python3 scripts/live_feed.py --log <trades.jsonl> --feed <copy of feed.json> --now <ISO time> --dry-run` (needs `pip install requests` for the tape_update import).
- Push to `main` and Pages redeploys in about a minute. Make big redesigns outside market hours (8:30-3:00 CT, Mon-Fri), and check the live page after a push.
