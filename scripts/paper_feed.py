#!/usr/bin/env python3
"""
paper_feed.py -- puts the paper clerk's tickets on the public tape.

Added 11/29 (user: "the site will be following the agent's paper
trades"). The live desk was paused 10/2, so site-build.py on the
private machine no longer runs; this script replaces it as the
market-hours writer of feed.json. Run by .github/workflows/paper-tape.yml
(on a ping from the clerk's branch, and on a 10-minute heartbeat during
market hours) against a read-only checkout of the clerk's branch of the
private repo.

Reads (clerk dir = logs/jj-clerk on claude/jolly-johnson-b9u9wn):
  option-score.csv          -- scored paper tickets (premium in, premium out)
  option-tickets-DATE.json  -- today's paper tickets, scored or not
  live_config.py            -- EVENT_FLAGS / HALF_DAYS for the calendar
                               (parsed with ast, never executed)

Writes, in feed.json only: tickets, stats, sparkline_cum_pct,
prior_week_sparkline_cum_pct, streak_last8, weeks, last_fill_at,
today_label, session_caption, closed_caption, calendar, tenor_calendar,
and the live-era fields that would otherwise show stale October data
(scan_log, scan_log_public, delayed_pass_lines, skip_summary,
narrative_line, desk_board, desk_events, board_movers). During market
hours it also writes session + generated_at, since tape_update.py
defers those to "the private loop" while the market is open. Every
other field (crypto board, news, macro, btc_range) is carried through
untouched.

Rules for what goes public (same spirit as the live site's own rule):
  - PAPER tickets only, rule set B (dated 2026-11-30 or later).
  - Only kind == "ticket"; log-only hypotheticals and POST-WINDOW data
    tickets are not shown.
  - No line tags, rule names, stops or targets -- symbol, side, times,
    premium in/out, % and one plain sentence.
  - Never invents a ticket: a ticket appears only once option-score.csv
    has scored it. An unscored ticket inside its 30-minute hold only
    flips the status pill to IN TRADE.

Exit used for the %: the clerk's live exit is the scalp -- stop or
target, or a time exit at 30 minutes. option_score.py scores stop/target
without the 30-minute cap, so a stop/target that lands after 30 minutes
(or none at all) is scored at the +30-minute premium instead.

Usage: python3 scripts/paper_feed.py --clerk PATH [--feed feed.json] [--dry-run]
"""
import argparse
import ast
import csv
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tape_update import build_session  # noqa: E402  (same session clock as the 24/7 refresh)

CT = ZoneInfo("America/Chicago")
ET = ZoneInfo("America/New_York")
RULESET_B_START = os.environ.get("PAPER_START", "2026-11-30")  # env override is for tests only
HOLD_MIN = 30


def ct_label(d):
    """'Mon 11/30' -- must match index.html's todayDayLabel()."""
    return f"{d.strftime('%a')} {d.month}/{d.day}"


def hm12(dt):
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d}{'a' if dt.hour < 12 else 'p'}"


def week_start(d):
    return d - timedelta(days=d.weekday())


def week_label(ws, last_day, current):
    end = "" if current else f"{last_day.month}/{last_day.day}"
    return f"{ws.month}/{ws.day}–{end}"


def parse_ct(day, hhmm):
    h, m = int(hhmm[:2]), int(hhmm[3:5])
    return datetime(day.year, day.month, day.day, h, m, tzinfo=CT)


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_ticket_json(clerk, day_iso):
    p = clerk / f"option-tickets-{day_iso}.json"
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text())
    except json.JSONDecodeError:
        return []
    return [t for t in data if isinstance(t, dict)]


def is_public_ticket(kind, note):
    return kind == "ticket" and not str(note or "").upper().startswith("POST-WINDOW")


def entry_time(day, tj):
    """Paper fill = the quote time if one was pulled, else the retest bar's close."""
    if tj and tj.get("quote_ct"):
        return parse_ct(day, tj["quote_ct"][:5])
    if tj and tj.get("retest_bar_utc"):
        rb = datetime.strptime(tj["retest_bar_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return (rb + timedelta(minutes=5)).astimezone(CT)
    return None


def thesis(sym, side):
    name = {"SPY": "The S&P 500", "QQQ": "The Nasdaq 100"}.get(sym, sym)
    if side == "long":
        return f"{name} pushed up through a level and held it on the retest. Paper call, same-day expiry."
    return f"{name} dropped through a level and held under it on the retest. Paper put, same-day expiry."


def build_tickets(clerk):
    score_path = clerk / "option-score.csv"
    rows = list(csv.DictReader(open(score_path))) if score_path.exists() else []
    tj_cache = {}
    out = []
    for r in rows:
        if r.get("date", "") < RULESET_B_START or not is_public_ticket(r.get("kind"), r.get("note")):
            continue
        day = date.fromisoformat(r["date"])
        sym, side = r["sym"], r["side"]
        parts = (r.get("option") or "").split()
        strike, otype = (parts[1], parts[2]) if len(parts) == 3 else ("", "call" if side == "long" else "put")
        if r["date"] not in tj_cache:
            tj_cache[r["date"]] = load_ticket_json(clerk, r["date"])
        tj = next((t for t in tj_cache[r["date"]]
                   if t.get("sym") == sym and t.get("side") == side and t.get("line_tag") == r.get("line_tag")
                   and str(t.get("strike")) == strike and is_public_ticket(t.get("kind"), t.get("note"))), None)
        p0 = fnum(r.get("entry_prem"))
        if not p0:
            continue
        t_in = entry_time(day, tj)
        exit_prem, t_out = None, None
        if r.get("exit_reason") in ("stop", "target") and r.get("exit_bar_ct") and fnum(r.get("exit_prem")) is not None:
            t_out = parse_ct(day, r["exit_bar_ct"]) + timedelta(minutes=5)
            exit_prem = fnum(r["exit_prem"])
            if t_in and (t_out - t_in) > timedelta(minutes=HOLD_MIN + 5):
                exit_prem, t_out = None, None
        if exit_prem is None:
            exit_prem = fnum(r.get("prem30"))
            t_out = (t_in + timedelta(minutes=HOLD_MIN)) if t_in else None
        if exit_prem is None:
            continue  # not scored yet -- never guess
        pct = round(100 * (exit_prem / p0 - 1), 1)
        dur = int((t_out - t_in).total_seconds() // 60) if (t_in and t_out) else None
        out.append({
            "_sort": (t_in or parse_ct(day, "00:00")).isoformat(),
            "_date": r["date"],
            "_pl": round(100 * (exit_prem - p0)),
            "_exit_iso": t_out.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t_out else None,
            "day": ct_label(day),
            "sym": sym,
            "dir": "call" if otype == "call" else "put",
            "pct": pct,
            "entry_price": f"{p0:.2f}",
            "exit_price": f"{exit_prem:.2f}",
            "entry": hm12(t_in) if t_in else None,
            "exit": hm12(t_out) if t_out else None,
            "dur": f"{dur} min" if dur is not None else None,
            "dte": "0DTE",
            "paper": True,
            "thesis": thesis(sym, side),
        })
    out.sort(key=lambda t: t["_sort"])
    return out


def open_position(clerk, now_ct, scored):
    """True when today has a public paper ticket that is unscored and still inside its hold."""
    day_iso = now_ct.date().isoformat()
    if day_iso < RULESET_B_START:
        return False
    scored_keys = {(t["_date"], t["sym"], t["entry_price"]) for t in scored}
    for tj in load_ticket_json(clerk, day_iso):
        if not is_public_ticket(tj.get("kind"), tj.get("note")):
            continue
        ask = fnum(tj.get("ask"))
        if ask is not None and (day_iso, tj.get("sym"), f"{ask:.2f}") in scored_keys:
            continue
        t_in = entry_time(now_ct.date(), tj)
        if t_in and t_in <= now_ct <= t_in + timedelta(minutes=HOLD_MIN + 10):
            return True
    return False


def fmt_pct(v):
    return f"{'+' if v > 0 else ''}{v:.1f}%"


def stats_for(week, prior, today_iso):
    n = len(week)
    wins = [t for t in week if t["pct"] >= 0]
    losses = [t for t in week if t["pct"] < 0]
    durs = sorted(int(t["dur"].split()[0]) for t in week if t.get("dur"))
    today = [t for t in week if t["_date"] == today_iso]
    tw = sum(1 for t in today if t["pct"] >= 0)
    prior_w = sum(1 for t in prior if t["pct"] >= 0)
    return {
        "record": f"{len(wins)}-{len(losses)}",
        "win_rate": f"{100 * len(wins) / n:.1f}%" if n else "—",
        "trades_this_week": n,
        "typical_hold": "0DTE",
        "avg_win": fmt_pct(sum(t["pct"] for t in wins) / len(wins)) if wins else "—",
        "avg_loss": fmt_pct(sum(t["pct"] for t in losses) / len(losses)) if losses else "—",
        "net_per_ticket": fmt_pct(sum(t["pct"] for t in week) / n) if n else "—",
        "hold_typ": f"{durs[len(durs) // 2]} min" if durs else "—",
        "prior_week_record": f"{prior_w}-{len(prior) - prior_w}" if prior else None,
        "prior_week_net_usd": sum(t["_pl"] for t in prior) if prior else None,
        "session_pnl_usd": sum(t["_pl"] for t in today),
        "today_record": f"{tw}-{len(today) - tw} today" if today else "",
        "paper": True,
    }


def cum(tickets):
    vals, s = [0], 0.0
    for t in tickets:
        s += t["pct"]
        vals.append(round(s, 1))
    return vals


def build_weeks(existing, tickets, this_ws):
    weeks = []
    for w in existing or []:
        if (w.get("week_start") or "9999") >= RULESET_B_START:
            continue
        if not w.get("locked", True) and w.get("record") in ("0-0", None):
            continue  # the empty "10/5-" row left over from the live desk
        w = dict(w, locked=True, product="live system (ended 10/2)")
        weeks.append(w)
    by_week = {}
    for t in tickets:
        by_week.setdefault(week_start(date.fromisoformat(t["_date"])), []).append(t)
    if this_ws.isoformat() >= RULESET_B_START:
        by_week.setdefault(this_ws, [])
    for ws in sorted(by_week):
        ts = by_week[ws]
        wins = sum(1 for t in ts if t["pct"] >= 0)
        durs = [int(t["dur"].split()[0]) for t in ts if t.get("dur")]
        current = ws == this_ws
        last_day = max((date.fromisoformat(t["_date"]) for t in ts), default=ws)
        weeks.append({
            "week_label": week_label(ws, last_day, current) + " (paper)",
            "week_start": ws.isoformat(),
            "record": f"{wins}-{len(ts) - wins}",
            "net_usd": sum(t["_pl"] for t in ts),
            "avg_hold": f"{round(sum(durs) / len(durs))} min" if durs else "—",
            "disasters": sum(1 for t in ts if t["pct"] <= -50),
            "product": "paper (rule set B)",
            "locked": not current,
        })
    return weeks


def read_calendar(clerk, today):
    p = clerk / "live_config.py"
    if not p.exists():
        return None
    flags, half = {}, set()
    try:
        tree = ast.parse(p.read_text())
    except SyntaxError:
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            try:
                val = ast.literal_eval(node.value)
            except ValueError:
                continue
            if name == "EVENT_FLAGS" and isinstance(val, dict):
                flags = val
            elif name == "HALF_DAYS":
                half = set(val)
    items = []
    for d in sorted(set(flags) | half):
        if d < today.isoformat():
            continue
        dd = date.fromisoformat(d)
        text = flags.get(d, "")
        if "day after" in text.lower():
            continue
        if "FOMC" in text and "decision" in text.lower():
            what = "FOMC rate decision"
        elif "FOMC" in text:
            what = "FOMC meeting begins"
        elif "shutdown" in text.lower():
            what = "Government funding deadline"
        elif d in half:
            what = "Half day, market closes 12:00 CT"
        else:
            continue
        if d in half and "Half day" not in what:
            what += " (half day)"
        when = f"{dd.strftime('%a')} {dd.month}/{dd.day}" + (" ~1:00 CT" if what == "FOMC rate decision" else "")
        items.append({"what": what, "when": when, "date": d})
    return items[:6]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clerk", required=True)
    ap.add_argument("--feed", default=str(Path(__file__).resolve().parent.parent / "feed.json"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--now", help="ISO time override for testing")
    a = ap.parse_args()

    clerk = Path(a.clerk)
    if not clerk.is_dir():
        print(f"ERROR: clerk dir {clerk} not found -- refusing to touch feed.json")
        sys.exit(1)
    feed_path = Path(a.feed)
    feed = json.loads(feed_path.read_text())

    now_utc = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    now_ct = now_utc.astimezone(CT)
    today = now_ct.date()
    this_ws = week_start(today)

    tickets = build_tickets(clerk)
    week = [t for t in tickets if week_start(date.fromisoformat(t["_date"])) == this_ws]
    prior_weeks = sorted({week_start(date.fromisoformat(t["_date"])) for t in tickets if week_start(date.fromisoformat(t["_date"])) < this_ws})
    prior = [t for t in tickets if prior_weeks and week_start(date.fromisoformat(t["_date"])) == prior_weeks[-1]]

    session = build_session(now_utc.astimezone(ET))
    session["desk_arms"] = None
    in_trade = session["market_state"] == "OPEN" and open_position(clerk, now_ct, tickets)
    session["position"] = "IN TRADE" if in_trade else "FLAT"

    today_n = sum(1 for t in tickets if t["_date"] == today.isoformat())
    st = stats_for(week, prior, today.isoformat())

    feed["tickets"] = [{k: v for k, v in t.items() if not k.startswith("_")} for t in reversed(tickets)]
    feed["stats"] = st
    feed["sparkline_cum_pct"] = cum(week)
    feed["prior_week_sparkline_cum_pct"] = cum(prior) if prior else []
    feed["streak_last8"] = ["W" if t["pct"] >= 0 else "L" for t in tickets[-8:]]
    feed["weeks"] = build_weeks(feed.get("weeks"), tickets, this_ws)
    feed["last_fill_at"] = tickets[-1]["_exit_iso"] if tickets else None
    feed["today_label"] = ct_label(today)
    feed["tenor_calendar"] = "SPY + QQQ same-day contracts · paper"
    feed["session_caption"] = (f"Paper desk: {today_n} paper ticket{'s' if today_n != 1 else ''} today." if today_n
                               else "Paper desk is watching SPY and QQQ. No paper tickets yet today.")
    dayname = now_ct.strftime("%A")
    feed["closed_caption"] = (f"{dayname}: {today_n} paper ticket{'s' if today_n != 1 else ''}. Paper week sits {st['record']}."
                              if session["market_state"] != "WEEKEND" else f"Paper week sits {st['record']}.")
    cal = read_calendar(clerk, today)
    if cal is not None:
        feed["calendar"] = cal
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
        print(json.dumps({k: feed[k] for k in ("session", "stats", "tickets", "weeks", "calendar", "streak_last8")}, indent=2))
        return
    feed_path.write_text(json.dumps(feed, indent=2))
    print(f"[paper_feed] wrote feed.json -- {len(tickets)} paper tickets, week {st['record']}, "
          f"market_state={session['market_state']}, position={session['position']}")


if __name__ == "__main__":
    main()
