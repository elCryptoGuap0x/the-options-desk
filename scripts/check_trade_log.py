#!/usr/bin/env python3
"""
check_trade_log.py -- gatekeeper for data/trades.jsonl before it reaches main.

Added 12/4 with the hourly sync (trades-sync.yml): a scheduled Claude
session pushes the log to the trades-sync branch, and this decides whether
it may be copied to main. The repo is public, so the log may carry only
what the page shows (CLAUDE.md): symbol, call/put, strike, expiry, times
and per-share premiums. Anything else -- quantities, dollar amounts, order
ids, account numbers, notes -- fails the check.

Rules:
  - every line is a JSON object with exactly the allowed keys:
      open:  event, id, sym, type, strike, expiry, time, premium
      close: event, id, time, premium [, how]   (how == "expired" only, premium 0)
  - times are UTC ISO "YYYY-MM-DDTHH:MM:SSZ"; premiums 0..10000; close
    premium 0 only when how == "expired"; each close has an open
  - no (id, event) row that is on main may disappear (--base)

Usage: python3 scripts/check_trade_log.py NEW.jsonl [--base CURRENT.jsonl]
Exit 0 = ok, 1 = rejected (reason printed).
"""
import argparse
import json
import re
import sys
from datetime import datetime

OPEN_KEYS = {"event", "id", "sym", "type", "strike", "expiry", "time", "premium"}
CLOSE_KEYS = {"event", "id", "time", "premium"}
ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[A-Z]{1,6}-[0-9.]+[CP]-[0-9a-f]{8}-\d+$")
TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def rows(path):
    out = []
    for n, line in enumerate(open(path), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"line {n}: not JSON")
        if not isinstance(r, dict):
            raise ValueError(f"line {n}: not an object")
        out.append((n, r))
    return out


def check(path):
    opens, closes = set(), []
    for n, r in rows(path):
        ev = r.get("event")
        if ev == "open":
            if set(r) != OPEN_KEYS:
                raise ValueError(f"line {n}: open keys {sorted(r)}")
            if not re.fullmatch(r"[A-Z]{1,6}", str(r["sym"])) or r["type"] not in ("call", "put"):
                raise ValueError(f"line {n}: bad sym/type")
            if not isinstance(r["strike"], (int, float)) or not 0 < r["strike"] < 100000:
                raise ValueError(f"line {n}: bad strike")
            datetime.strptime(str(r["expiry"]), "%Y-%m-%d")
            if r["id"] in opens:
                raise ValueError(f"line {n}: duplicate open {r['id']}")
            opens.add(r["id"])
        elif ev == "close":
            keys = set(r) - {"how"}
            if keys != CLOSE_KEYS:
                raise ValueError(f"line {n}: close keys {sorted(r)}")
            if "how" in r and (r["how"] != "expired" or r["premium"] != 0):
                raise ValueError(f"line {n}: 'how' must be 'expired' with premium 0")
            if r["premium"] == 0 and r.get("how") != "expired":
                raise ValueError(f"line {n}: premium 0 without how=expired")
            closes.append((n, r["id"]))
        else:
            raise ValueError(f"line {n}: event {ev!r}")
        if not isinstance(r["id"], str) or not ID_RE.match(r["id"]):
            raise ValueError(f"line {n}: bad id")
        if not TIME_RE.match(str(r["time"])):
            raise ValueError(f"line {n}: bad time")
        p = r["premium"]
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 10000:
            raise ValueError(f"line {n}: bad premium")
    for n, tid in closes:
        if tid not in opens:
            raise ValueError(f"line {n}: close without open {tid}")
    return {(r["id"], r["event"]) for _, r in rows(path)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("new")
    ap.add_argument("--base")
    a = ap.parse_args()
    try:
        keys = check(a.new)
        if a.base:
            missing = {(r["id"], r["event"]) for _, r in rows(a.base)} - keys
            if missing:
                raise ValueError(f"rows on main would disappear: {sorted(missing)[:5]}")
    except (ValueError, KeyError, TypeError, OSError) as e:
        print(f"[check_trade_log] REJECTED: {e}")
        sys.exit(1)
    print(f"[check_trade_log] ok: {len(keys)} rows")


if __name__ == "__main__":
    main()
