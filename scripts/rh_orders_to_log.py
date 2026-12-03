#!/usr/bin/env python3
"""
rh_orders_to_log.py -- turns Robinhood option orders into the site's trade log.

Added 12/3. The account's trades are placed in Robinhood (by hand or by an
agent); GitHub can't log in there, so whoever has the Robinhood connector
(a Claude session) dumps get_option_orders' JSON for the agentic account
and runs this, then commits data/trades.jsonl.

Input: one or more JSON files, each the raw get_option_orders response
({"data": {"orders": [...]}}) or a bare list of orders. Only FILLED
executions count; cancelled, rejected and unfilled orders are ignored.

Pairing: per contract (option_id), fills are walked in time order. A
position opens on the first buy-to-open fill while flat, and closes when
the contracts sold back bring it to flat again. Entry premium = average of
all buy fills in that round trip, exit = average of all sell fills
(weighted by contracts). The open time is the first buy, the close time
the fill that made it flat.

Output: data/trades.jsonl in the format scripts/live_feed.py reads. It is
in a PUBLIC repo, so it carries only what the page itself shows: symbol,
call/put, strike, expiry, times and premiums per share. Contract counts,
dollar amounts, order ids and account numbers are never written.

Rewrites the whole file from the orders given, merged with what is
already there (by trade id), so running it twice is harmless.

Usage: python3 scripts/rh_orders_to_log.py ORDERS.json [MORE.json ...] [--log data/trades.jsonl]
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path


def load_orders(paths):
    out = []
    for p in paths:
        d = json.loads(Path(p).read_text())
        if isinstance(d, dict):
            d = (d.get("data") or d).get("orders") or []
        out.extend(d)
    return out


def fills(orders):
    seen = set()
    for o in orders:
        sym = o.get("chain_symbol")
        for leg in o.get("legs") or []:
            for ex in leg.get("executions") or []:
                if ex["id"] in seen:
                    continue
                seen.add(ex["id"])
                yield {
                    "option_id": leg["option_id"],
                    "sym": sym,
                    "type": leg["option_type"],
                    "strike": float(leg["strike_price"]),
                    "expiry": leg["expiration_date"],
                    "side": leg["side"],
                    "effect": leg.get("position_effect"),
                    "time": ex["timestamp"],
                    "price": float(ex["price"]),
                    "qty": float(ex["quantity"]),
                }


def iso_z(ts):
    # "2026-12-03T15:19:54.133000Z" -> "2026-12-03T15:19:54Z"
    return ts.split(".")[0].rstrip("Z") + "Z"


def trade_id(opened, oid, n):
    # e.g. 2026-12-03-QQQ-674C-5fbcf44e-1 (date, contract, short contract id, round trip #)
    return f"{opened['time'][:10]}-{opened['sym']}-{opened['strike']:g}{opened['type'][0].upper()}-{oid[:8]}-{n}"


def round_trips(fs):
    by_contract = defaultdict(list)
    for f in fs:
        by_contract[f["option_id"]].append(f)
    events = []
    for oid, lst in by_contract.items():
        lst.sort(key=lambda f: f["time"])
        pos, buys, sells, opened, n = 0.0, [], [], None, 0
        for f in lst:
            if f["side"] == "buy":
                if pos == 0:
                    opened, buys, sells, n = f, [], [], n + 1
                buys.append(f)
                pos += f["qty"]
            elif f["side"] == "sell" and pos > 0:
                sells.append(f)
                pos -= f["qty"]
            else:
                continue  # a sell with no open position on record: not ours to guess
            tid = trade_id(opened, oid, n)
            if pos <= 1e-9 and sells:
                avg_in = sum(b["price"] * b["qty"] for b in buys) / sum(b["qty"] for b in buys)
                avg_out = sum(s["price"] * s["qty"] for s in sells) / sum(s["qty"] for s in sells)
                events.append(("open", tid, opened, avg_in))
                events.append(("close", tid, f, avg_out))
                pos, buys, sells = 0.0, [], []
        if pos > 1e-9 and buys:
            avg_in = sum(b["price"] * b["qty"] for b in buys) / sum(b["qty"] for b in buys)
            events.append(("open", trade_id(opened, oid, n), opened, avg_in))
    lines = []
    for kind, tid, f, prem in events:
        rec = {"event": kind, "id": tid, "time": iso_z(f["time"]), "premium": round(prem, 4)}
        if kind == "open":
            rec = {"event": "open", "id": tid, "sym": f["sym"], "type": f["type"],
                   "strike": f["strike"], "expiry": f["expiry"], "time": iso_z(f["time"]),
                   "premium": round(prem, 4)}
        lines.append(rec)
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("orders", nargs="+")
    ap.add_argument("--log", default=str(Path(__file__).resolve().parent.parent / "data" / "trades.jsonl"))
    a = ap.parse_args()

    new = round_trips(list(fills(load_orders(a.orders))))
    log = Path(a.log)
    merged = {}
    if log.exists():
        for line in log.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                merged[(r["id"], r["event"])] = r
    for r in new:
        merged[(r["id"], r["event"])] = r  # newer data wins (e.g. an open that later closed)
    rows = sorted(merged.values(), key=lambda r: (r["time"], r["event"] != "open"))
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    closes = sum(1 for r in rows if r["event"] == "close")
    print(f"[rh_orders_to_log] {log}: {len(rows) - closes} trades, {closes} closed")


if __name__ == "__main__":
    main()
