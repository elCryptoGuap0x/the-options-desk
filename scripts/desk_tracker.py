#!/usr/bin/env python3
"""
desk_tracker.py -- puts the clerk's market and options tracking on the site.

Added 12/3 (user: "update the site with the session's market and options
info"). The clerk (the RH-Agentic-Backup session, trading retired 12/3)
tracks SPY, QQQ and nine leaders and commits its state every 5 minutes to
the clerk's private repo (repo variable CLERK_REPO), branch claude/jolly-johnson-b9u9wn,
logs/jj-clerk/state/. desk-tape.yml checks those files out read-only and
runs this script, which writes ONE field: feed["desk_tracker"].

Reads (state dir, DATE = the newest date with a prior-close file, today or
earlier):
  prior-close-DATE.json   {SYM: close}
  board-quotes-DATE.json  {asof, SYM: price}       premarket prices
  simple-DATE.json        {bars: {SPY|QQQ: [[iso,o,h,l,c,v],...]}}
  leader-bars-DATE.json   {bars: {SYM: [[iso,o,h,l,c,v],...]}}
  levels-DATE.json        {SPY|QQQ: {PMH, PML, PDH, PDL, PDC}}
  oi-DATE.json            {asof, SPY|QQQ: {call: {strike: oi}, put: {...}}}

Same arithmetic as the clerk's own board.py: once session bars exist the
reference is the ticker's own VWAP (cumulative (h+l+c)/3 x volume), before
that the prior close; state is above / at / below by a 0.05% band.

Public rule (CLAUDE.md, no strategy): the clerk's and the user's ALERT LINES
(lines-DATE.json, alerts-*.json) are never read here, so they can never
reach the page. Key levels are the standard public ones (premarket and
prior-day high/low/close) and open interest is public exchange data.

Usage: python3 scripts/desk_tracker.py --state DIR [--feed feed.json] [--now ISO] [--dry-run]
A missing state dir leaves feed.json untouched.
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
SYMS = ["SPY", "QQQ", "NVDA", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "AVGO", "TSLA", "SMH"]
LEVEL_ORDER = ["PMH", "PDH", "PDC", "PDL", "PML"]
LEVEL_NAMES = {"PMH": "Premarket high", "PML": "Premarket low", "PDH": "Prior-day high",
               "PDL": "Prior-day low", "PDC": "Prior close"}
BAND = 0.0005  # 0.05%, the clerk's own above/at/below band


def load(state, name, d):
    p = state / f"{name}-{d}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError:
        print(f"[desk_tracker] unreadable {p.name} -- skipped")
        return None


def days_with(state, name):
    pre = name + "-"
    return sorted(p.name[len(pre):-len(".json")] for p in state.glob(f"{pre}*.json")
                  if len(p.name) == len(pre) + len("YYYY-MM-DD.json"))


def pick_date(state, today):
    # 12/4 fix: the clerk doesn't always write prior-close/levels for a new
    # day (it didn't on 12/4), so a day with session bars counts too.
    days = set(days_with(state, "prior-close")) | set(days_with(state, "simple"))
    days = sorted(d for d in days if d <= today.isoformat())
    return days[-1] if days else None


def prior_day_inputs(state, d):
    """(prior closes, {SPY|QQQ: {PDH, PDL, PDC}}) from the previous day's bars,
    for days the clerk wrote bars but no prior-close/levels file."""
    prev = [x for x in days_with(state, "simple") if x < d]
    if not prev:
        return {}, {}
    p = prev[-1]
    bars = dict((load(state, "leader-bars", p) or {}).get("bars") or {})
    bars.update((load(state, "simple", p) or {}).get("bars") or {})
    pc, lv = {}, {}
    for s, b in bars.items():
        if not b:
            continue
        pc[s] = float(b[-1][4])
        if s in ("SPY", "QQQ"):
            lv[s] = {"PDH": max(float(x[2]) for x in b), "PDL": min(float(x[3]) for x in b), "PDC": pc[s]}
    return pc, lv


def vwap(bars):
    pv = v = 0.0
    for b in bars:
        h, l, c, vol = float(b[2]), float(b[3]), float(b[4]), float(b[5])
        pv += (h + l + c) / 3 * vol
        v += vol
    return pv / v if v else None


def bar_end_ct(iso):
    t = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) + timedelta(minutes=5)
    return t.astimezone(CT)


def hm(dt):
    return f"{dt.hour % 12 or 12}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'} CT"


def build(state, d):
    pc = load(state, "prior-close", d) or {}
    quotes = load(state, "board-quotes", d) or {}
    simple = (load(state, "simple", d) or {}).get("bars") or {}
    leaders = (load(state, "leader-bars", d) or {}).get("bars") or {}
    levels = load(state, "levels", d) or {}
    oi = load(state, "oi", d) or {}
    if not pc or not levels:
        pc_prev, lv_prev = prior_day_inputs(state, d)
        pc = pc or pc_prev
        levels = levels or lv_prev

    tickers, last_bar = [], None
    for s in SYMS:
        bars = simple.get(s) or leaders.get(s) or []
        if bars:
            price, ref, ref_name = float(bars[-1][4]), vwap(bars), "VWAP"
            end = bar_end_ct(bars[-1][0])
            last_bar = max(last_bar, end) if last_bar else end
        else:
            price, ref, ref_name = quotes.get(s), pc.get(s), "prior close"
        if price is None or not ref:
            continue
        r = (price - ref) / ref
        tickers.append({
            "sym": s,
            "price": round(float(price), 2),
            "chg_pct": round(100 * (price / pc[s] - 1), 2) if pc.get(s) else None,
            "ref": round(ref, 2),
            "ref_name": ref_name,
            "state": "above" if r > BAND else ("below" if r < -BAND else "at"),
        })
    asof = (f"{hm(last_bar)} (5-minute bars)" if last_bar
            else (str(quotes.get("asof", "")).split(" (")[0] + " (premarket)") if quotes.get("asof") else None)

    prices = {t["sym"]: t["price"] for t in tickers}
    lv_out = {}
    for s in ("SPY", "QQQ"):
        lv = levels.get(s) or {}
        rows = [{"key": k, "name": LEVEL_NAMES[k], "px": round(float(lv[k]), 2),
                 "dist": round(float(lv[k]) - prices[s], 2) if s in prices else None}
                for k in LEVEL_ORDER if k in lv]
        if rows:
            lv_out[s] = sorted(rows, key=lambda x: -x["px"])

    oi_out = {}
    for s in ("SPY", "QQQ"):
        o = oi.get(s) or {}
        calls, puts = o.get("call") or {}, o.get("put") or {}
        strikes = sorted(set(calls) | set(puts), key=float, reverse=True)
        if not strikes:
            continue
        oi_out[s] = {
            "rows": [{"strike": k, "call": calls.get(k), "put": puts.get(k)} for k in strikes],
            "top_call": max(calls, key=calls.get) if calls else None,
            "top_put": max(puts, key=puts.get) if puts else None,
        }
    return {
        "date": d,
        "phase": "session" if last_bar else "premarket",
        "asof": asof,
        "tickers": tickers,
        "levels": lv_out,
        "oi": oi_out,
        "oi_asof": oi.get("asof"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--feed", default=str(Path(__file__).resolve().parent.parent / "feed.json"))
    ap.add_argument("--now", help="ISO time override for testing")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    state = Path(a.state)
    if not state.is_dir():
        print(f"[desk_tracker] no state dir at {state} -- leaving desk_tracker as is")
        return
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    d = pick_date(state, now.astimezone(CT).date())
    if not d:
        print("[desk_tracker] no clerk state files -- leaving desk_tracker as is")
        return
    tracker = build(state, d)
    # a new day with a prior-close file but no prices yet (no bars, no
    # premarket quotes): keep showing the last session instead of a blank
    while not tracker["tickers"]:
        prev = [x for x in set(days_with(state, "prior-close")) | set(days_with(state, "simple")) if x < d]
        if not prev:
            break
        d = max(prev)
        tracker = build(state, d)
    if a.dry_run:
        print(json.dumps(tracker, indent=2))
        return
    feed_path = Path(a.feed)
    feed = json.loads(feed_path.read_text())
    feed["desk_tracker"] = tracker
    feed_path.write_text(json.dumps(feed, indent=2))
    print(f"[desk_tracker] wrote desk_tracker -- {d}, {len(tracker['tickers'])} tickers, as of {tracker['asof']}")


if __name__ == "__main__":
    main()
