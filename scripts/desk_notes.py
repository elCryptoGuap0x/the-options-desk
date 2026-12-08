#!/usr/bin/env python3
"""
desk_notes.py -- the "Desk notes" timeline: what the market did today, as
a handful of dated one-liners instead of a 5-minute firehose.

Added 12/4 (user: "follow the clerk from the other session's market
updates, but maybe not every 5 minutes like the clerk"). Reads the same
clerk state files as desk_tracker.py (5-minute bars for SPY/QQQ and the
nine leaders, prior closes, premarket/prior-day levels) and writes ONE
field: feed["desk_notes"] = {date, asof, notes: [{t, iso, sym, kind, tone,
text}, ...]} (oldest first). Everything is computed mechanically from bars,
so re-running it on the same files gives the same notes.

A note is written only when something happens:
  open     first bar: SPY/QQQ open vs prior close
  level    SPY/QQQ crosses a public key level (premarket high/low, prior-day
           high/low/close) and HOLDS it for 3 five-minute closes (the
           clerk's own rule), or pokes through and closes back (a failed
           break, at most once a day per level)
  vwap     SPY/QQQ moves to the other side of VWAP and holds 3 closes
           (at most one VWAP note per symbol per 30 minutes)
  high/low new high or low of the day, after the first 30 minutes, at most
           once an hour per symbol and direction
  breadth  on the hour, 10:00-2:00 CT: how many of the nine leaders sit
           above their VWAP, plus the strongest and weakest on the day
  close    the 3:00 CT close: SPY/QQQ and how many leaders finished green
  premarket  before the open (12/8): one note, SPY/QQQ vs yesterday's close,
           the premarket range so far and the biggest leader moves
A normal day comes to roughly 10-20 notes.

Public rules (CLAUDE.md): no strategy. The clerk's and the user's ALERT
LINES (lines-*.json, alerts-*.json) are never read, so they can't leak;
only standard public levels and prices are used, no trade ideas, no
"would have" language.

Usage: python3 scripts/desk_notes.py --state DIR [--feed feed.json] [--now ISO] [--dry-run]
A missing state dir or no bars leaves feed.json untouched.
"""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from desk_tracker import BAND, CT, LEVEL_NAMES, bar_end_ct, hm, load, pick_date, prior_day_inputs

MAIN = ["SPY", "QQQ"]
LEADERS = ["NVDA", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "AVGO", "TSLA", "SMH"]
HOLD = 3                      # closes past a line before it counts as held
VWAP_GAP = timedelta(minutes=30)
EXTREME_GAP = timedelta(minutes=60)
LEVEL_TEXT = {"PMH": "the premarket high", "PML": "the premarket low", "PDH": "yesterday's high",
              "PDL": "yesterday's low", "PDC": "yesterday's close"}


def parse_bars(rows):
    out = []
    for r in rows or []:
        try:
            t = datetime.strptime(r[0], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            out.append({"t": t, "o": float(r[1]), "h": float(r[2]), "l": float(r[3]),
                        "c": float(r[4]), "v": float(r[5])})
        except (ValueError, IndexError, TypeError):
            continue
    out.sort(key=lambda b: b["t"])
    return out


def running_vwap(bars):
    pv = v = 0.0
    out = []
    for b in bars:
        pv += (b["h"] + b["l"] + b["c"]) / 3 * b["v"]
        v += b["v"]
        out.append(pv / v if v else b["c"])
    return out


def pct(a, b):
    return 100 * (a / b - 1) if b else None


def fpct(x):
    return f"{x:+.2f}%" if x is not None else "n/a"


def note(t_end, sym, kind, tone, text):
    ct = t_end.astimezone(CT)
    return {"t": hm(ct), "iso": t_end.strftime("%Y-%m-%dT%H:%M:%SZ"), "sym": sym,
            "kind": kind, "tone": tone, "text": text}


def end_of(b):
    return b["t"] + timedelta(minutes=5)


def level_notes(sym, bars, levels):
    """Held and failed breaks of the public key levels, merged per bar."""
    held, failed = {}, []
    for key, raw in (levels or {}).items():
        if key not in LEVEL_TEXT:
            continue
        try:
            L = float(raw)
        except (TypeError, ValueError):
            continue
        if not L:
            continue
        side = "above" if bars[0]["o"] > L else "below"
        pending, failed_once = None, False
        for b in bars:
            c = b["c"]
            s = side if c == L else ("above" if c > L else "below")
            if pending is None:
                if s != side:
                    pending = [s, 1]
                continue
            if s == pending[0]:
                pending[1] += 1
                if pending[1] >= HOLD:
                    side, pending = s, None
                    held.setdefault((end_of(b), side), []).append((key, L))
            else:
                direction = pending[0]
                pending = None
                if not failed_once:
                    failed_once = True
                    word = "over" if direction == "above" else "under"
                    back = "back under" if direction == "above" else "back over"
                    failed.append(note(end_of(b), sym, "level", "neutral",
                                       f"{sym} poked {word} {LEVEL_TEXT[key]} ({L:.2f}) "
                                       f"but closed {back} it."))
    out = list(failed)
    for (t_end, side), lv in held.items():
        lv.sort(key=lambda x: -x[1] if side == "above" else x[1])
        names = " and ".join(f"{LEVEL_TEXT[k]} ({v:.2f})" for k, v in lv)
        it = "them" if len(lv) > 1 else "it"
        if side == "above":
            text = f"{sym} broke above {names} and held {it} for three 5-minute closes."
        else:
            text = f"{sym} lost {names} and stayed below {it} for three 5-minute closes."
        out.append(note(t_end, sym, "level", "good" if side == "above" else "bad", text))
    return out


def vwap_notes(sym, bars, vw):
    out, side, pending, last = [], None, None, None
    for b, v in zip(bars, vw):
        r = (b["c"] - v) / v
        s = "above" if r > BAND else ("below" if r < -BAND else None)
        if s is None or s == side:
            pending = None
            continue
        if pending and pending[0] == s:
            pending[1] += 1
        else:
            pending = [s, 1]
        if pending[1] < HOLD:
            continue
        first = side is None
        side, pending = s, None
        if first:
            continue  # the opening side isn't news; a change of side is
        t = end_of(b)
        if last and t - last < VWAP_GAP:
            continue
        last = t
        text = (f"{sym} moved back above VWAP ({v:.2f}) and held it." if s == "above"
                else f"{sym} slipped below VWAP ({v:.2f}) and stayed there.")
        out.append(note(t, sym, "vwap", "good" if s == "above" else "bad", text))
    return out


def extreme_notes(sym, bars):
    out = []
    if len(bars) <= 6:
        return out
    hi = max(b["h"] for b in bars[:6])
    lo = min(b["l"] for b in bars[:6])
    last = {"high": None, "low": None}
    for b in bars[6:]:
        t = end_of(b)
        if b["h"] > hi:
            hi = b["h"]
            if last["high"] is None or t - last["high"] >= EXTREME_GAP:
                last["high"] = t
                out.append(note(t, sym, "high", "good", f"{sym} made a new high of the day at {hi:.2f}."))
        if b["l"] < lo:
            lo = b["l"]
            if last["low"] is None or t - last["low"] >= EXTREME_GAP:
                last["low"] = t
                out.append(note(t, sym, "low", "bad", f"{sym} made a new low of the day at {lo:.2f}."))
    return out


def leader_snapshot(leaders, pc, upto):
    """(above, total, [(sym, chg vs prior close)]) using leader bars ending at or before `upto`."""
    above, total, chg = 0, 0, []
    for s in LEADERS:
        bars = [b for b in leaders.get(s, []) if end_of(b) <= upto]
        if not bars:
            continue
        total += 1
        v = running_vwap(bars)[-1]
        if (bars[-1]["c"] - v) / v > BAND:
            above += 1
        if pc.get(s):
            chg.append((s, pct(bars[-1]["c"], float(pc[s]))))
    return above, total, chg


def breadth_notes(main_bars, leaders, pc):
    out = []
    for b in main_bars:
        t = end_of(b)
        ct = t.astimezone(CT)
        if ct.minute != 0 or not 10 <= ct.hour <= 14:
            continue
        above, total, chg = leader_snapshot(leaders, pc, t)
        if not total:
            continue
        text = f"Leaders: {above} of {total} above their VWAP."
        if chg:
            chg.sort(key=lambda x: x[1])
            text += f" Strongest {chg[-1][0]} {fpct(chg[-1][1])}, weakest {chg[0][0]} {fpct(chg[0][1])} on the day."
        tone = "good" if above * 2 > total else ("bad" if above * 2 < total else "neutral")
        out.append(note(t, "", "breadth", tone, text))
    return out


def build(state, d, now=None):
    pc = load(state, "prior-close", d) or {}
    simple = (load(state, "simple", d) or {}).get("bars") or {}
    leaders_raw = (load(state, "leader-bars", d) or {}).get("bars") or {}
    levels = load(state, "levels", d) or {}
    if not pc or not levels:
        pc_prev, lv_prev = prior_day_inputs(state, d)
        pc = pc or pc_prev
        levels = levels or lv_prev

    def upto(bars):  # only finished bars (matters for --now replays)
        return [b for b in bars if now is None or end_of(b) <= now]

    main = {s: upto(parse_bars(simple.get(s))) for s in MAIN}
    main = {s: b for s, b in main.items() if b}
    leaders = {s: upto(parse_bars(leaders_raw.get(s))) for s in LEADERS}
    if not main:
        return None

    notes = []
    opens = []
    for s, bars in main.items():
        o = bars[0]["o"]
        p = pct(o, float(pc[s])) if pc.get(s) else None
        opens.append(f"{s} {o:.2f} ({fpct(p)})" if p is not None else f"{s} {o:.2f}")
    first = min(b[0]["t"] for b in main.values())
    gaps = [pct(b[0]["o"], float(pc[s])) for s, b in main.items() if pc.get(s)]
    tone = "neutral" if not gaps else ("good" if min(gaps) > 0 else ("bad" if max(gaps) < 0 else "neutral"))
    notes.append(note(first, "", "open", tone, "Open: " + ", ".join(opens) + " vs yesterday's close."))

    for s, bars in main.items():
        notes += level_notes(s, bars, levels.get(s))
        notes += vwap_notes(s, bars, running_vwap(bars))
        notes += extreme_notes(s, bars)
    ref = max(main.values(), key=len)
    notes += breadth_notes(ref, leaders, pc)

    last_end = max(end_of(b[-1]) for b in main.values())
    if last_end.astimezone(CT).hour >= 15:
        parts = []
        for s, bars in main.items():
            p = pct(bars[-1]["c"], float(pc[s])) if pc.get(s) else None
            parts.append(f"{s} {bars[-1]['c']:.2f} ({fpct(p)})")
        _, total, chg = leader_snapshot(leaders, pc, last_end)
        green = sum(1 for _, c in chg if c > 0)
        text = "Close: " + ", ".join(parts) + "."
        if chg:
            text += f" {green} of {len(chg)} leaders finished green."
        closes = [pct(b[-1]["c"], float(pc[s])) for s, b in main.items() if pc.get(s)]
        tone = "neutral" if not closes else ("good" if min(closes) > 0 else ("bad" if max(closes) < 0 else "neutral"))
        notes.append(note(last_end, "", "close", tone, text))

    order = {"open": 0, "level": 1, "vwap": 2, "high": 3, "low": 3, "breadth": 4, "close": 5}
    notes.sort(key=lambda n: (n["iso"], order.get(n["kind"], 9), n["sym"]))
    return {"date": d, "asof": hm(last_end.astimezone(CT)), "notes": notes}


def premarket(state, d):
    """12/8 (user: "useful even if I don't trade"): before the open, one
    mechanical note on where SPY, QQQ and the leaders sit against yesterday's
    close, from the premarket quotes and levels clerk_fill.py writes."""
    q = load(state, "board-quotes", d) or {}
    pc = load(state, "prior-close", d) or {}
    lv = load(state, "levels", d) or {}
    if not q or not pc or not any(q.get(s) for s in MAIN):
        return None
    asof = str(q.get("asof", "")).split(" (")[0]
    parts, ranges = [], []
    for s in MAIN:
        if q.get(s) and pc.get(s):
            parts.append(f"{s} {float(q[s]):.2f} ({fpct(pct(float(q[s]), float(pc[s])))})")
        r = lv.get(s) or {}
        if r.get("PMH") and r.get("PML"):
            ranges.append(f"{s} {float(r['PML']):.2f}-{float(r['PMH']):.2f}")
    text = "Premarket: " + ", ".join(parts) + " vs yesterday's close."
    if ranges:
        text += " Range so far: " + ", ".join(ranges) + "."
    chg = sorted((pct(float(q[s]), float(pc[s])), s) for s in LEADERS if q.get(s) and pc.get(s))
    if chg:
        up = [f"{s} {fpct(c)}" for c, s in reversed(chg) if c > 0][:2]
        dn = [f"{s} {fpct(c)}" for c, s in chg if c < 0][:2]
        bits = []
        if up:
            bits.append("up most " + ", ".join(up))
        if dn:
            bits.append("down most " + ", ".join(dn))
        text += f" Leaders: {sum(1 for c, _ in chg if c > 0)} of {len(chg)} green; " + "; ".join(bits) + "."
    gaps = [pct(float(q[s]), float(pc[s])) for s in MAIN if q.get(s) and pc.get(s)]
    tone = "neutral" if not gaps else ("good" if min(gaps) > 0 else ("bad" if max(gaps) < 0 else "neutral"))
    return {"date": d, "phase": "premarket", "asof": asof,
            "notes": [{"t": asof, "iso": "", "sym": "", "kind": "premarket", "tone": tone, "text": text}]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--feed", default=str(Path(__file__).resolve().parent.parent / "feed.json"))
    ap.add_argument("--now", help="ISO time override for testing")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    state = Path(a.state)
    if not state.is_dir():
        print(f"[desk_notes] no state dir at {state} -- leaving desk_notes as is")
        return
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    today = now.astimezone(CT).date()
    # newest day that actually has session bars (premarket-only days have none yet)
    d = pick_date(state, today)
    out = build(state, d, now.astimezone(timezone.utc)) if d else None
    if not out and d == today.isoformat():
        out = premarket(state, d)
    if not out:
        print("[desk_notes] no session bars yet -- leaving desk_notes as is")
        return
    if a.dry_run:
        for n in out["notes"]:
            print(f"{n['t']:>12}  [{n['kind']:<7}] {n['text']}")
        print(f"-- {len(out['notes'])} notes, {out['date']}, as of {out['asof']}")
        return
    feed_path = Path(a.feed)
    feed = json.loads(feed_path.read_text())
    feed["desk_notes"] = out
    feed_path.write_text(json.dumps(feed, indent=2))
    print(f"[desk_notes] wrote desk_notes -- {out['date']}, {len(out['notes'])} notes, as of {out['asof']}")


if __name__ == "__main__":
    main()
