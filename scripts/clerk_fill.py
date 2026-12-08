#!/usr/bin/env python3
"""
clerk_fill.py -- fills in whatever the clerk didn't write, from public data,
so the Desk tracker and Desk notes never stall.

Added 12/4 (user: "fix so it doesn't happen again"). That morning the clerk
(RH-Agentic-Backup) wrote its 5-minute bars but no prior-close, levels or
open-interest file, and the site stayed on 12/3. desk-tape.yml now runs
this right after checking out the clerk's state and before desk_tracker.py
and desk_notes.py. It writes into that checkout (never committed anywhere),
in the clerk's own file formats, and only fills gaps:

  prior-close-DATE.json  missing -> previous session's last 5-min close (Yahoo)
  levels-DATE.json       missing -> PDH/PDL/PDC from the previous session,
                         PMH/PML from today's premarket bars (Yahoo)
  simple-DATE.json       missing or >10 min behind Yahoo -> Yahoo's SPY/QQQ bars
  leader-bars-DATE.json  same, for the nine leaders

Open interest (oi-DATE.json) is NOT filled: Cboe's delayed-quotes API refuses
automated requests, so when the clerk doesn't write it the OI panel stays
hidden rather than showing an old day's numbers.

The clerk's own files always win while they're current. Weekends are left
alone. Premarket (12/8): from the first premarket bar (3:00 CT) until the
open it fills prior-close, levels (PMH/PML so far) and board-quotes (last
premarket price per symbol), so the tracker rolls to the new day.
Never touches lines-*.json or alerts-*.json.

Usage: python3 scripts/clerk_fill.py --state DIR [--now ISO]
Network failures are printed and skipped; it never fails the run.
"""
import argparse
import json
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

CT = ZoneInfo("America/Chicago")
MAIN = ["SPY", "QQQ"]
LEADERS = ["NVDA", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "AVGO", "TSLA", "SMH"]
OPEN, CLOSE, PRE = time(8, 30), time(15, 0), time(3, 0)
STALE = timedelta(minutes=10)


def log(msg):
    print(f"[clerk_fill] {msg}")


def yahoo_bars(sym):
    """[(utc datetime, o, h, l, c, v)] for the last 5 days, premarket included."""
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                     params={"interval": "5m", "range": "5d", "includePrePost": "true"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    out = []
    for i, ts in enumerate(res.get("timestamp") or []):
        vals = [q[k][i] for k in ("open", "high", "low", "close")]
        if any(v is None for v in vals):
            continue
        out.append((datetime.fromtimestamp(ts, timezone.utc), *vals, q["volume"][i] or 0))
    return out


def split(bars, today):
    """(previous session's regular bars, today's premarket bars, today's regular bars)."""
    reg = {}
    pre = []
    for b in bars:
        ct = b[0].astimezone(CT)
        if OPEN <= ct.time() < CLOSE:
            reg.setdefault(ct.date(), []).append(b)
        elif ct.date() == today and PRE <= ct.time() < OPEN:
            pre.append(b)
    prev_days = sorted(d for d in reg if d < today)
    return (reg[prev_days[-1]] if prev_days else []), pre, reg.get(today, [])


def as_rows(bars, now):
    rows = []
    for t, o, h, l, c, v in bars:
        if t + timedelta(minutes=5) > now:
            continue  # bar still forming
        rows.append([t.strftime("%Y-%m-%dT%H:%M:%SZ"), f"{o:.4f}", f"{h:.4f}", f"{l:.4f}", f"{c:.4f}", str(int(v))])
    return rows


def last_end(rows):
    if not rows:
        return None
    return datetime.strptime(rows[-1][0], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) + timedelta(minutes=5)


def read(p):
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--now", help="ISO time override for testing")
    a = ap.parse_args()

    now = datetime.fromisoformat(a.now).astimezone(timezone.utc) if a.now else datetime.now(timezone.utc)
    today = now.astimezone(CT).date()
    if today.weekday() >= 5:
        log("weekend -- nothing to fill")
        return
    state = Path(a.state)
    state.mkdir(parents=True, exist_ok=True)
    d = today.isoformat()

    data = {}
    for s in MAIN + LEADERS:
        try:
            data[s] = split(yahoo_bars(s), today)
        except Exception as e:
            log(f"Yahoo {s} failed: {e}")
    if not data:
        log("no Yahoo data -- leaving the clerk's files as they are")
        return
    session = any(as_rows(v[2], now) for v in data.values())
    pre_rows = {s: as_rows(v[1], now) for s, v in data.items()}
    pre_rows = {s: r for s, r in pre_rows.items() if r}
    if not session and not pre_rows:
        log("no premarket or session bars yet today -- the site keeps showing the last session")
        return

    # prior close
    p = state / f"prior-close-{d}.json"
    if not read(p):
        pc = {s: round(v[0][-1][4], 2) for s, v in data.items() if v[0]}
        if pc:
            p.write_text(json.dumps(pc))
            log(f"wrote {p.name} ({len(pc)} symbols)")

    # key levels
    p = state / f"levels-{d}.json"
    if not read(p):
        lv = {}
        for s in MAIN:
            if s not in data:
                continue
            prev, pre, _ = data[s]
            row = {}
            if pre:
                row["PMH"] = round(max(b[2] for b in pre), 2)
                row["PML"] = round(min(b[3] for b in pre), 2)
            if prev:
                row["PDH"] = round(max(b[2] for b in prev), 2)
                row["PDL"] = round(min(b[3] for b in prev), 2)
                row["PDC"] = round(prev[-1][4], 2)
            if row:
                lv[s] = row
        # 12/8 premarket mode: before the open PMH/PML are "so far". The
        # checkout is fresh every run, so the next run recomputes them.
        if lv:
            p.write_text(json.dumps(lv))
            log(f"wrote {p.name}")

    # premarket prices (12/8, user: "useful even if I don't trade"): the last
    # finished premarket bar, in the clerk's board-quotes format.
    if not session:
        p = state / f"board-quotes-{d}.json"
        if not read(p):
            last = max(last_end(r) for r in pre_rows.values()).astimezone(CT)
            q = {"asof": f"{last.hour % 12 or 12}:{last.minute:02d} {'AM' if last.hour < 12 else 'PM'} CT (premarket 5-minute bars)"}
            q.update({s: round(float(r[-1][4]), 2) for s, r in pre_rows.items()})
            p.write_text(json.dumps(q))
            log(f"wrote {p.name} ({len(pre_rows)} symbols)")
        return

    # session bars
    for name, syms in (("simple", MAIN), ("leader-bars", LEADERS)):
        p = state / f"{name}-{d}.json"
        clerk = (read(p) or {}).get("bars") or {}
        ours = {s: as_rows(data[s][2], now) for s in syms if s in data}
        ours = {s: r for s, r in ours.items() if r}
        if not ours:
            continue
        theirs_end = min((last_end(clerk.get(s)) or datetime.min.replace(tzinfo=timezone.utc)) for s in syms)
        ours_end = max(last_end(r) for r in ours.values())
        if not clerk or ours_end - theirs_end > STALE:
            p.write_text(json.dumps({"bars": ours, "source": "yahoo"}))
            log(f"wrote {p.name} from Yahoo (clerk's {'missing' if not clerk else 'behind'})")


if __name__ == "__main__":
    main()
