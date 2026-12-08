#!/usr/bin/env python3
"""
live_feed.py -- puts the agentic account's REAL trades on the public tape.

Added 12/3 (user: "It won't be paper tickets anymore, but true trades
[from] that agentic account"). Replaces paper_feed.py as the writer of the
trade fields in feed.json. Run by .github/workflows/desk-tape.yml against a
read-only checkout of the trading agent's log.

THE LOG (written by the trading agent, read here; this repo never writes it)
One JSON object per line, append-only. Two events per trade, same "id":

  {"event": "open",  "id": "2026-12-03-1", "sym": "SPY", "type": "call",
   "strike": 735, "expiry": "2026-12-03", "time": "2026-12-03T15:05:12Z",
   "premium": 1.42}
  {"event": "close", "id": "2026-12-03-1", "time": "2026-12-03T15:31:40Z",
   "premium": 1.88}

  time     -- the fill time, ISO 8601 with an offset or Z
  premium  -- the fill price per share (Robinhood's option price), not x100
  how      -- on a close only, "expired" for an option that expired with no
              sale (premium 0); only written once the broker confirms it
  Any other keys (qty, order ids, reasons, stops...) are ignored and never
  published.

Public rules (see CLAUDE.md), enforced here:
  - Percent only: symbol, call/put, times, premium in/out, %. Quantity and
    dollar P&L are never written to feed.json.
  - No strategy: the agent's own words are never published; the one
    sentence per ticket is generated from symbol/side/hold only.
  - Never invents a ticket: a trade shows once it has both a fill in and a
    fill out. An open trade only flips the status pill to IN TRADE.
  - Fresh start 12/8 (user): all earlier trades and weeks, the September
    live-system record included, were removed; weeks come from the log only.

Usage: python3 scripts/live_feed.py --log PATH [--feed feed.json]
                                    [--calendar-config live_config.py] [--dry-run]
A missing log file is treated as "no trades yet" (the site starts at 0-0).
"""
import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paper_feed import (CT, ET, ct_label, cum, fmt_pct, hm12,  # noqa: E402
                        read_calendar, week_label, week_start)
from tape_update import build_session  # noqa: E402

LIVE_PRODUCT = "agentic account"


def parse_time(s):
    dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"time without a timezone: {s!r}")
    return dt.astimezone(CT)


def fnum(x):
    try:
        v = float(x)
        return v if v == v else None  # NaN guard
    except (TypeError, ValueError):
        return None


def read_log(path):
    """-> (closed trades, open trades), each a list of dicts, oldest first.
    Bad lines are reported and skipped, never guessed at."""
    opens, closes = {}, {}
    if not path.exists():
        print(f"[live_feed] no log at {path} -- treating as no trades yet")
        return [], []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
            kind, tid = ev["event"], str(ev["id"])
            t = parse_time(ev["time"])
            prem = fnum(ev.get("premium"))
            # An open needs a real positive fill. A close may be 0 only when
            # it is an expiry the broker confirmed ("how": "expired").
            expired = kind == "close" and ev.get("how") == "expired"
            if prem is None or prem < 0 or (prem == 0 and not expired):
                raise ValueError("premium missing or not positive")
            if kind == "open":
                side = str(ev["type"]).lower()
                if side not in ("call", "put"):
                    raise ValueError(f"type must be call or put, got {side!r}")
                opens[tid] = {"id": tid, "sym": str(ev["sym"]).upper(), "type": side,
                              "expiry": ev.get("expiry"), "t_in": t, "p_in": prem}
            elif kind == "close":
                closes[tid] = {"t_out": t, "p_out": prem, "expired": expired}
            else:
                raise ValueError(f"unknown event {kind!r}")
        except (KeyError, ValueError, TypeError, json.JSONDecodeError) as e:
            print(f"[live_feed] skipping log line {n}: {e}")
    closed, still_open = [], []
    for tid, o in opens.items():
        c = closes.get(tid)
        if c and c["t_out"] >= o["t_in"]:
            closed.append({**o, **c})
        elif c:
            print(f"[live_feed] skipping trade {tid}: closes before it opens")
        else:
            still_open.append(o)
    for tid in closes.keys() - opens.keys():
        print(f"[live_feed] skipping close for {tid}: no matching open")
    closed.sort(key=lambda t: t["t_in"])
    still_open.sort(key=lambda t: t["t_in"])
    return closed, still_open


def dte_label(t):
    try:
        d = (date.fromisoformat(str(t["expiry"])[:10]) - t["t_in"].date()).days
        return f"{d}DTE" if d >= 0 else None
    except (TypeError, ValueError):
        return None


def sentence(sym, side, mins, expired=False):
    if expired:
        return f"Bought a {sym} {side} and held it to expiration; it expired worthless. Real fills, averaged across the position."
    held = f"held {mins} minute{'s' if mins != 1 else ''}" if mins is not None else "closed the same day"
    return f"Bought a {sym} {side}, {held}. Real fills, averaged across the position."


def to_ticket(t):
    pct = round(100 * (t["p_out"] / t["p_in"] - 1), 1)
    mins = int((t["t_out"] - t["t_in"]).total_seconds() // 60)
    return {
        "_date": t["t_in"].date().isoformat(),
        "_exit_iso": t["t_out"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "day": ct_label(t["t_in"].date()),
        "sym": t["sym"],
        "dir": t["type"],
        "pct": pct,
        "entry_price": f"{t['p_in']:.2f}",
        "exit_price": f"{t['p_out']:.2f}",
        "entry": hm12(t["t_in"]),
        "exit": hm12(t["t_out"]),
        "dur": f"{mins} min",
        "dte": dte_label(t) or "",
        "thesis": sentence(t["sym"], t["type"], mins, t.get("expired", False)),
    }


def stats_for(week, prior, today_iso):
    n = len(week)
    wins = [t for t in week if t["pct"] >= 0]
    losses = [t for t in week if t["pct"] < 0]
    durs = sorted(int(t["dur"].split()[0]) for t in week)
    today = [t for t in week if t["_date"] == today_iso]
    tw = sum(1 for t in today if t["pct"] >= 0)
    prior_w = sum(1 for t in prior if t["pct"] >= 0)
    dtes = sorted(t["dte"] for t in week if t["dte"])
    return {
        "record": f"{len(wins)}-{len(losses)}",
        "win_rate": f"{100 * len(wins) / n:.1f}%" if n else "—",
        "trades_this_week": n,
        "typical_hold": max(set(dtes), key=dtes.count) if dtes else "—",
        "avg_win": fmt_pct(sum(t["pct"] for t in wins) / len(wins)) if wins else "—",
        "avg_loss": fmt_pct(sum(t["pct"] for t in losses) / len(losses)) if losses else "—",
        "net_per_ticket": fmt_pct(sum(t["pct"] for t in week) / n) if n else "—",
        "hold_typ": f"{durs[len(durs) // 2]} min" if durs else "—",
        "prior_week_record": f"{prior_w}-{len(prior) - prior_w}" if prior else None,
        "prior_week_net_usd": None,   # percent only, by rule
        "session_pnl_usd": None,      # percent only, by rule
        "today_record": f"{tw}-{len(today) - tw} today" if today else "",
        "paper": False,
    }


def build_weeks(existing, tickets, this_ws):
    # Fresh start (user, 12/8): every earlier row, the September live-system
    # record included, is dropped; the weeks are rebuilt from the log alone.
    weeks = []
    by_week = {}
    for t in tickets:
        by_week.setdefault(week_start(date.fromisoformat(t["_date"])), []).append(t)
    by_week.setdefault(this_ws, [])
    for ws in sorted(by_week):
        ts = by_week[ws]
        wins = sum(1 for t in ts if t["pct"] >= 0)
        durs = [int(t["dur"].split()[0]) for t in ts]
        current = ws == this_ws
        last_day = max((date.fromisoformat(t["_date"]) for t in ts), default=ws)
        weeks.append({
            "week_label": week_label(ws, last_day, current),
            "week_start": ws.isoformat(),
            "record": f"{wins}-{len(ts) - wins}",
            "net_usd": None,
            "net_pct_avg": round(sum(t["pct"] for t in ts) / len(ts), 1) if ts else None,
            "avg_hold": f"{round(sum(durs) / len(durs))} min" if durs else "—",
            "disasters": sum(1 for t in ts if t["pct"] <= -50),
            "product": LIVE_PRODUCT,
            "locked": not current,
        })
    return weeks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--feed", default=str(Path(__file__).resolve().parent.parent / "feed.json"))
    ap.add_argument("--calendar-config", help="a live_config.py with EVENT_FLAGS/HALF_DAYS (optional)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--now", help="ISO time override for testing")
    a = ap.parse_args()

    feed_path = Path(a.feed)
    feed = json.loads(feed_path.read_text())
    now_utc = (datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)).astimezone(timezone.utc)
    now_ct = now_utc.astimezone(CT)
    today = now_ct.date()
    this_ws = week_start(today)

    closed, still_open = read_log(Path(a.log))
    tickets = [to_ticket(t) for t in closed]
    week = [t for t in tickets if week_start(date.fromisoformat(t["_date"])) == this_ws]
    prior_ws = sorted({week_start(date.fromisoformat(t["_date"])) for t in tickets} - {this_ws}, reverse=True)
    prior_ws = [w for w in prior_ws if w < this_ws]
    prior = [t for t in tickets if prior_ws and week_start(date.fromisoformat(t["_date"])) == prior_ws[0]]

    session = build_session(now_utc.astimezone(ET))
    session["desk_arms"] = None
    in_trade = any(o["t_in"].date() == today for o in still_open)
    session["position"] = "IN TRADE" if (session["market_state"] == "OPEN" and in_trade) else "FLAT"

    today_n = sum(1 for t in tickets if t["_date"] == today.isoformat())
    st = stats_for(week, prior, today.isoformat())
    plural = lambda n: f"{n} trade{'s' if n != 1 else ''}"

    feed["tickets"] = [{k: v for k, v in t.items() if not k.startswith("_")} for t in reversed(tickets)]
    feed["stats"] = st
    feed["sparkline_cum_pct"] = cum(week)
    feed["prior_week_sparkline_cum_pct"] = cum(prior) if prior else []
    feed["streak_last8"] = ["W" if t["pct"] >= 0 else "L" for t in tickets[-8:]]
    feed["weeks"] = build_weeks(feed.get("weeks"), tickets, this_ws)
    feed["last_fill_at"] = tickets[-1]["_exit_iso"] if tickets else None
    feed["today_label"] = ct_label(today)
    feed["tenor_calendar"] = "Real trades · agentic account"
    # 12/8: no trades this week -> no trade captions (the market sections lead)
    feed["session_caption"] = "" if not week else (f"Agentic account: {plural(today_n)} closed today." if today_n
                               else "Agentic account is live. No closed trades yet today.")
    feed["closed_caption"] = "" if not week else (f"{now_ct.strftime('%A')}: {plural(today_n)}. Week sits {st['record']}."
                              if session["market_state"] != "WEEKEND" else f"Week sits {st['record']}.")
    if a.calendar_config:
        cal = read_calendar(Path(a.calendar_config).parent, today) if Path(a.calendar_config).exists() else None
        if cal is not None:
            feed["calendar"] = cal
    feed["calendar"] = [c for c in (feed.get("calendar") or []) if str(c.get("date", "9999")) >= today.isoformat()]
    for k, v in {"scan_log": [], "scan_log_public": "", "delayed_pass_lines": [], "skip_summary": [],
                 "narrative_line": None, "desk_board": [], "desk_events": {},
                 "board_movers": {"up": [], "down": []}, "roast": ""}.items():
        feed[k] = v
    if session["market_state"] == "OPEN":
        feed["session"] = session
        feed["generated_at"] = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        feed.setdefault("session", session)["desk_arms"] = None

    if a.dry_run:
        print(json.dumps({k: feed[k] for k in ("session", "stats", "tickets", "weeks", "streak_last8")}, indent=2))
        return
    feed_path.write_text(json.dumps(feed, indent=2))
    print(f"[live_feed] wrote feed.json -- {len(tickets)} closed trades, {len(still_open)} open, "
          f"week {st['record']}, market_state={session['market_state']}, position={session['position']}")


if __name__ == "__main__":
    main()
