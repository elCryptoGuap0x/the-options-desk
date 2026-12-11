#!/usr/bin/env python3
"""
desk_commentary.py -- puts the clerk's plain-English market commentary on the site.

Added 12/7 (user: "I've made the clerk add some commentary for the market
data, that way it's just not numbers"). The clerk (RH-Agentic-Backup session)
writes logs/jj-clerk/state/commentary-YYYY-MM-DD.json in its private repo:

    {"lines": [{"t": "08:35 CT", "text": "Stocks opened lower, ..."}, ...]}

desk-tape.yml checks those files out read-only with the rest of the clerk's
state and runs this script, which writes ONE field: feed["desk_commentary"]
    {"date": "YYYY-MM-DD", "asof": "9:05 AM CT", "lines": [{"t", "text"}, ...]}
from the newest commentary file dated today or earlier (None if there is none).

The clerk is asked to describe, never advise. This script is the safety net
for the public-page rules (CLAUDE.md: no strategy, never the agent's own notes
or reasons): any line with bias, bull/bear cases, if/then levels, entries,
exits, targets, stops, buy/sell calls or first-person trading talk is dropped
whole, never edited. Dropped lines are counted in the log but their text is
never printed (Actions logs on this public repo are public).
"""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CT = ZoneInfo("America/Chicago")
MAX_LINES = 40      # newest kept per day
MAX_CHARS = 600     # per line
T_RE = re.compile(r"^(\d{1,2}):(\d{2}) CT$")
# 12/11: 12/9 and 12/10 kept 0 of 47 lines. Times like "10:05 AM CT",
# "10:05 am", "10:05" or "2026-12-10T10:05" are normalised to "HH:MM CT"
# (24-hour) before the check; the content rules below are unchanged.
T_ANY = re.compile(r"(?:\d{4}-\d{2}-\d{2}[T ])?(\d{1,2}):(\d{2})(?::\d{2})?\s*([AaPp]\.?[Mm]\.?)?\s*(?:CT|CST|CDT)?$")


def norm_time(t):
    m = T_ANY.fullmatch(t.strip())
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2)), (m.group(3) or "").lower().replace(".", "")
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    return f"{h}:{mi:02d} CT" if h < 24 and mi < 60 else None

BLOCK = [re.compile(p, re.I) for p in [
    r"\bbias(ed)?\b", r"\bbull(ish)?[- ]case\b", r"\bbear(ish)?[- ]case\b", r"\bset-?ups?\b",
    r"\bentr(y|ies)\b", r"\bexits?\b", r"\btargets?\b", r"\bstop[- ]?loss", r"\bstops?\b", r"\btake[- ]profit",
    r"\bwatch(ing)? (for|whether|if)\b", r"\bkey (level|thing) to watch\b",
    r"\bif\b[^.;]*\b(reclaims?|holds?|breaks?|loses?|clears?|fails?)\b",
    r"\b(go|going|get|getting|went) (long|short)\b", r"\b(long|short) (calls?|puts?|positions?|exposure|side)\b",
    r"\b(buy|sell|buying|selling) (calls?|puts?|the dip|the rip|here|now|it|this)\b",
    r"\b(should|could|would) (buy|sell|enter|exit|add|trim)\b",
    r"\bpositions?\b", r"\b(no|took|taking|placed|placing|a) trades?\b", r"\btrade (idea|plan)s?\b", r"\bin a trade\b",
    r"\b(we|we're|we've|our|us|my|me)\b", r"\bnot (financial )?advice\b", r"\brecommend",
    r"https?://", r"<[^>]+>",
]]
FIRST_PERSON_I = re.compile(r"\bI(['’](m|ve|d|ll))?\b")  # capital I only


def blocked(text):
    return any(p.search(text) for p in BLOCK) or bool(FIRST_PERSON_I.search(text))


def asof_label(t):
    m = T_RE.match(t)
    h, mi = int(m.group(1)), int(m.group(2))
    return f"{(h - 1) % 12 + 1}:{mi:02d} {'AM' if h < 12 else 'PM'} CT"


def load(state, today):
    files = sorted(p for p in state.glob("commentary-*.json")
                   if re.fullmatch(r"commentary-\d{4}-\d{2}-\d{2}\.json", p.name) and p.stem[11:] <= today)
    for path in reversed(files):
        try:
            raw = json.loads(path.read_text())
        except (OSError, ValueError):
            print(f"[desk_commentary] {path.name}: unreadable, skipped")
            continue
        return path.stem[11:], raw
    return None, None


def clean(raw, why=None):
    """Kept lines and the drop count. `why` (a dict) gets counts per reason,
    never text: Actions logs are public."""
    why = {} if why is None else why
    kept, dropped = [], 0
    lines = (raw or {}).get("lines") if isinstance(raw, dict) else raw
    for ln in lines or []:
        if not isinstance(ln, dict):
            reason = "not an object"
        else:
            t = norm_time(str(ln.get("t", ln.get("time", ""))))
            text = " ".join(str(ln.get("text", "")).split())
            reason = ("bad time" if not t else "empty" if not text else "too long" if len(text) > MAX_CHARS
                      else "rule" if blocked(text) else None)
        if reason:
            dropped += 1
            why[reason] = why.get(reason, 0) + 1
            continue
        kept.append({"t": t, "text": text})
    kept.sort(key=lambda x: tuple(int(v) for v in T_RE.match(x["t"]).groups()))
    return kept[-MAX_LINES:], dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, help="clerk state dir (logs/jj-clerk/state)")
    ap.add_argument("--feed", default=str(ROOT / "feed.json"))
    ap.add_argument("--now", help="ISO time, for testing")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now).astimezone(CT) if a.now else datetime.now(CT)
    day, raw = load(Path(a.state), now.date().isoformat())
    out = None
    if day:
        why = {}
        lines, dropped = clean(raw, why)
        if lines:
            out = {"date": day, "asof": asof_label(lines[-1]["t"]), "lines": lines}
        print(f"[desk_commentary] {day}: {len(lines)} lines kept, {dropped} dropped"
              + (f" ({', '.join(f'{k}: {v}' for k, v in sorted(why.items()))})" if why else ""))
    else:
        print("[desk_commentary] no commentary file yet")
    feed_path = Path(a.feed)
    feed = json.loads(feed_path.read_text())
    feed["desk_commentary"] = out
    if a.dry_run:
        print(json.dumps(out, indent=1)[:1500])
        return
    feed_path.write_text(json.dumps(feed, indent=2) + "\n")
    print(f"[desk_commentary] wrote desk_commentary -- {out['date'] + ', ' + str(len(out['lines'])) + ' lines' if out else 'none'}")


if __name__ == "__main__":
    main()
