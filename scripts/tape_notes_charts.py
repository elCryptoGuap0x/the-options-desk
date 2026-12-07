#!/usr/bin/env python3
"""
tape_notes_charts.py -- draws the charts and infographics in Tape Notes.

Added 12/6 (user: "these issues need infographics, charts, etc. to help new
traders learn what trading options is, and specifically 0DTE"). Every chart
is plain inline SVG written into the tape-notes*.html pages between markers:

    <!--chart:NAME-->  ...generated...  <!--/chart-->

so this script can be re-run any time (edit a chart here, run it, commit).
Hover tooltips come from tape-notes-charts.js, which each page loads.

Numbers: the option-price charts are a textbook Black-Scholes model
(no rates or dividends, 15% implied volatility unless stated, an invented
underlying at 600), labelled "Model" on the chart itself -- they show the
shape of the mechanics, not any real contract. The Issue 06 charts use real
SPY 5-minute bars, levels and open interest from the clerk's saved files
(public market data), labelled with their date.

Palette (validated with the dataviz skill's validator against the page
surface #141a21, dark): blue #4a8be0, gold #c4912a, violet #a070dc, used in
that order. Profit/loss shading is the page's good/bad, always with a text
label.

Usage: python3 scripts/tape_notes_charts.py [--state DIR]   (DIR = clerk state, for the chapter on this site's levels)
Run scripts/build_tape_notes.py first: it writes the pages with empty markers.
"""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from math import erf, exp, log, sqrt
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CT = ZoneInfo("America/Chicago")
C1, C2, C3 = "#4a8be0", "#c4912a", "#a070dc"
GOOD, BAD = "#3a8f5c", "#a4483f"
INK, MUTED, DIM, LINE = "#d5dde6", "#8b9aab", "#5e6d7c", "#24303c"
W, H = 360, 210
PAD = dict(l=40, r=14, t=14, b=30)
YEAR_HOURS = 252 * 6.5  # trading-time years: a session is 6.5 hours


# ---------------------------------------------------------------- model
def ncdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def npdf(x):
    return exp(-x * x / 2) / sqrt(2 * 3.141592653589793)


def bs(S, K, hours, iv=0.15, call=True):
    if hours <= 0:
        return max(S - K, 0) if call else max(K - S, 0)
    T = hours / YEAR_HOURS
    d1 = (log(S / K) + 0.5 * iv * iv * T) / (iv * sqrt(T))
    d2 = d1 - iv * sqrt(T)
    c = S * ncdf(d1) - K * ncdf(d2)
    return c if call else c - S + K


def delta(S, K, hours, iv=0.15):
    T = hours / YEAR_HOURS
    return ncdf((log(S / K) + 0.5 * iv * iv * T) / (iv * sqrt(T)))


def p_itm(S, K, hours, iv=0.15):
    T = hours / YEAR_HOURS
    return ncdf((log(S / K) - 0.5 * iv * iv * T) / (iv * sqrt(T)))


# ---------------------------------------------------------------- drawing
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Plot:
    def __init__(self, x0, x1, y0, y1, w=W, h=H, pad=None):
        self.x0, self.x1, self.y0, self.y1, self.w, self.h = x0, x1, y0, y1, w, h
        self.p = dict(PAD, **(pad or {}))
        self.parts = []

    def X(self, x):
        return self.p["l"] + (x - self.x0) / (self.x1 - self.x0) * (self.w - self.p["l"] - self.p["r"])

    def Y(self, y):
        return self.h - self.p["b"] - (y - self.y0) / (self.y1 - self.y0) * (self.h - self.p["t"] - self.p["b"])

    def add(self, s):
        self.parts.append(s)

    def grid_y(self, ticks, fmt=lambda v: f"{v:g}"):
        for v in ticks:
            y = self.Y(v)
            self.add(f'<line x1="{self.p["l"]}" x2="{self.w - self.p["r"]}" y1="{y:.1f}" y2="{y:.1f}" stroke="{LINE}" stroke-width="1"/>')
            self.add(f'<text x="{self.p["l"] - 5}" y="{y + 3.5:.1f}" text-anchor="end" class="ax">{esc(fmt(v))}</text>')

    def ticks_x(self, ticks):
        for v, lab in ticks:
            self.add(f'<text x="{self.X(v):.1f}" y="{self.h - self.p["b"] + 15}" text-anchor="middle" class="ax">{esc(lab)}</text>')

    def baseline(self, y=0):
        yy = self.Y(y)
        self.add(f'<line x1="{self.p["l"]}" x2="{self.w - self.p["r"]}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{MUTED}" stroke-width="1"/>')

    def line(self, pts, color, width=2, dash=None):
        d = " ".join(f"{'M' if i == 0 else 'L'}{self.X(x):.1f},{self.Y(y):.1f}" for i, (x, y) in enumerate(pts))
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"{da}/>')

    def area(self, pts, y_base, color, opacity=0.16):
        d = f"M{self.X(pts[0][0]):.1f},{self.Y(y_base):.1f} " + " ".join(f"L{self.X(x):.1f},{self.Y(y):.1f}" for x, y in pts)
        d += f" L{self.X(pts[-1][0]):.1f},{self.Y(y_base):.1f} Z"
        self.add(f'<path d="{d}" fill="{color}" fill-opacity="{opacity}" stroke="none"/>')

    def label(self, x, y, text, color=INK, anchor="start", dy=0, cls="lb"):
        self.add(f'<text x="{self.X(x):.1f}" y="{self.Y(y) + dy:.1f}" text-anchor="{anchor}" class="{cls}" fill="{color}">{esc(text)}</text>')

    def dot(self, x, y, color, r=4):
        self.add(f'<circle cx="{self.X(x):.1f}" cy="{self.Y(y):.1f}" r="{r}" fill="{color}" stroke="#141a21" stroke-width="2"/>')

    def svg(self, aria):
        return (f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(aria)}">' + "".join(self.parts) + "</svg>")


def hv(p, x_first, x_last, d):
    """Attach the plot's pixel bounds so tape-notes-charts.js can map a pointer to a data index."""
    d["px"] = [round(p.X(x_first), 1), round(p.X(x_last), 1)]
    d["py"] = [p.p["t"], p.h - p.p["b"]]
    return d


def figure(title, svg, caption, tag="Model · illustrative", hover=None, legend=None):
    data = f'<script type="application/json" class="tn-data">{json.dumps(hover)}</script>' if hover else ""
    leg = ""
    if legend:
        leg = '<div class="tn-legend">' + "".join(
            f'<span><i style="background:{c}"></i>{esc(n)}</span>' for n, c in legend) + "</div>"
    return (f'<figure class="tn-chart"><div class="tn-head"><span class="tn-title">{esc(title)}</span>'
            f'<span class="ex-tag">{esc(tag)}</span></div>{leg}{svg}{data}'
            f'<figcaption>{caption}</figcaption></figure>')


def hours_ticks():
    # x = hours since 8:30 CT
    return [(0, "8:30"), (1.5, "10:00"), (3.5, "12:00"), (5.5, "2:00"), (6.5, "3:00")]


def ct_label(h):
    t = datetime(2000, 1, 1, 8, 30) + timedelta(hours=h)
    return f"{t.hour % 12 or 12}:{t.minute:02d}"


# ---------------------------------------------------------------- charts
def chart_decay():
    xs = [i / 20 for i in range(0, 131)]  # 0..6.5h
    pts = [(x, bs(600, 600, 6.5 - x)) for x in xs]
    p = Plot(0, 6.5, 0, 2.5)
    p.grid_y([0, 0.5, 1, 1.5, 2, 2.5], lambda v: f"${v:.2f}" if v else "$0")
    p.ticks_x(hours_ticks())
    p.area(pts, 0, C2, 0.10)
    p.line(pts, C2)
    p.dot(0, pts[0][1], C2)
    p.label(0.12, pts[0][1], f"${pts[0][1]:.2f} at the open", dy=-8)
    noon = 3.5
    p.dot(noon, bs(600, 600, 3), C2)
    p.label(noon, bs(600, 600, 3), f"${bs(600, 600, 3):.2f} at noon", dy=-9, anchor="middle")
    p.dot(5.5, bs(600, 600, 1), C2)
    p.label(5.5, bs(600, 600, 1), f"${bs(600, 600, 1):.2f} at 2:00", dy=-9, anchor="end")
    hover = hv(p, xs[0], xs[::2][-1], {"x": [ct_label(x) for x in xs[::2]], "series": [{"name": "600 call", "color": C2,
             "fmt": "$", "v": [round(y, 2) for _, y in pts[::2]]}]})
    return figure("Value of an at-the-money 0DTE call if the stock never moves",
                  p.svg("Premium of a 600 call with the stock pinned at 600 falls from about 2.26 at the open to 0 at 3:00, slowly at first and fastest in the last hour."),
                  "Stock pinned at 600 all day, 600-strike call, 15% implied volatility. Half the value is still there at noon; most of it disappears after 2:00.",
                  hover=hover)


def chart_payoff(call=True, short=False, title=None, small=False):
    K, prem = 600, 2.00
    xs = [590 + i * 0.25 for i in range(0, 81)]
    sign = -1 if short else 1
    pnl = lambda s: sign * ((max(s - K, 0) if call else max(K - s, 0)) - prem)
    pts = [(s, pnl(s)) for s in xs]
    w = 175 if small else W
    p = Plot(590, 610, -10, 10, w=w, h=190, pad=dict(l=30, r=8))
    p.grid_y([-10, -5, 0, 5, 10], lambda v: f"{v:+g}" if v else "0")
    p.ticks_x([(590, "590"), (600, "600"), (610, "610")])
    pos = [(x, max(y, 0)) for x, y in pts]
    neg = [(x, min(y, 0)) for x, y in pts]
    p.area(pos, 0, GOOD, 0.22)
    p.area(neg, 0, BAD, 0.22)
    p.baseline(0)
    p.line(pts, C1)
    be = K + prem if call else K - prem
    if not small:
        p.dot(be, 0, C1)
        p.label(be + (0.4 if call else -0.4), 0, f"breakeven {be:g}", dy=-8, anchor="start" if call else "end")
        p.label(594 if call else 606, -prem, f"max loss: the ${prem:.2f} paid", dy=16, anchor="middle", color=MUTED)
    p.label(609.5 if call != short else 590.5, 9 if not short else -9, "profit" if not short else "loss",
            anchor="end" if call != short else "start", color=INK, dy=0)
    hover = hv(p, xs[0], xs[::2][-1], {"x": [f"{s:g}" for s in xs[::2]], "xname": "SPY at 3:00",
             "series": [{"name": "P/L per share", "color": C1, "fmt": "$+", "v": [round(pnl(s), 2) for s in xs[::2]]}]})
    who = ("Short " if short else "Long ") + ("600 call" if call else "600 put")
    return figure(title or f"{who} at expiry, bought for $2.00", p.svg(f"{who} profit and loss at expiry"),
                  "", hover=hover), who


def chart_payoff_pair(a, b, caption, title):
    fa, na = a
    fb, nb = b
    strip = lambda f: f[f.index("<svg"):f.index("</svg>") + 6] + (f[f.index('<script type="application/json"'):f.index("</script>") + 9] if "tn-data" in f else "")
    return (f'<figure class="tn-chart"><div class="tn-head"><span class="tn-title">{esc(title)}</span>'
            f'<span class="ex-tag">Model · at expiry</span></div><div class="tn-pair">'
            f'<div><div class="tn-sub">{esc(na)}</div>{strip(fa)}</div><div><div class="tn-sub">{esc(nb)}</div>{strip(fb)}</div>'
            f'</div><figcaption>{caption}</figcaption></figure>')


def chart_moneyness():
    S = 600
    strikes = [590, 595, 600, 605, 610]
    p = Plot(586, 614, 0, 1, h=118, pad=dict(t=8, b=30, l=12, r=12))
    y = 0.55
    p.add(f'<line x1="{p.X(586):.1f}" x2="{p.X(614):.1f}" y1="{p.Y(y):.1f}" y2="{p.Y(y):.1f}" stroke="{MUTED}" stroke-width="1"/>')
    p.add(f'<rect x="{p.X(586):.1f}" y="{p.Y(0.85):.1f}" width="{p.X(S) - p.X(586):.1f}" height="{p.Y(0.25) - p.Y(0.85):.1f}" fill="{GOOD}" fill-opacity="0.14"/>')
    p.add(f'<rect x="{p.X(S):.1f}" y="{p.Y(0.85):.1f}" width="{p.X(614) - p.X(S):.1f}" height="{p.Y(0.25) - p.Y(0.85):.1f}" fill="{BAD}" fill-opacity="0.12"/>')
    for k in strikes:
        p.add(f'<line x1="{p.X(k):.1f}" x2="{p.X(k):.1f}" y1="{p.Y(y) - 5:.1f}" y2="{p.Y(y) + 5:.1f}" stroke="{MUTED}" stroke-width="1.5"/>')
        p.label(k, 0.08, f"{k}", anchor="middle", color=MUTED, cls="ax")
    p.add(f'<line x1="{p.X(S):.1f}" x2="{p.X(S):.1f}" y1="{p.Y(0.95):.1f}" y2="{p.Y(0.2):.1f}" stroke="{C2}" stroke-width="2"/>')
    p.label(S, 0.95, "SPY 600", anchor="middle", color=INK, dy=-1)
    p.label(593, 0.66, "calls here: in the money", anchor="middle", color=INK)
    p.label(593, 0.36, "puts here: out of the money", anchor="middle", color=MUTED)
    p.label(607, 0.66, "calls here: out of the money", anchor="middle", color=MUTED)
    p.label(607, 0.36, "puts here: in the money", anchor="middle", color=INK)
    return figure("Strikes below the price vs above it", p.svg("Strike ladder: strikes below 600 are in the money for calls and out for puts; strikes above 600 the reverse."),
                  "The strike nearest the price (600) is at the money for both.", tag="Example · invented numbers")


def chart_value_split():
    S, h = 600, 5  # 10:00 CT
    rows = [(590, "590 call (in)"), (600, "600 call (at)"), (608, "608 call (out)")]
    p = Plot(0, 12, 0, 3, h=150, pad=dict(l=94, b=26, t=8))
    p.ticks_x([(0, "$0"), (4, "$4"), (8, "$8"), (12, "$12")])
    for v in (0, 4, 8, 12):
        p.add(f'<line x1="{p.X(v):.1f}" x2="{p.X(v):.1f}" y1="{p.p["t"]}" y2="{p.h - p.p["b"]}" stroke="{LINE}"/>')
    for i, (K, name) in enumerate(rows):
        prem = bs(S, K, h)
        intr = max(S - K, 0)
        ext = prem - intr
        y_top, bh = p.Y(2.75 - i) , (p.Y(0) - p.Y(0.55))
        x0 = p.X(0)
        if intr > 0:
            p.add(f'<rect x="{x0:.1f}" y="{y_top:.1f}" width="{p.X(intr) - x0 - 1:.1f}" height="{bh:.1f}" rx="2" fill="{C1}"><title>Intrinsic ${intr:.2f}</title></rect>')
        xs = p.X(intr) + (1 if intr else 0)
        p.add(f'<rect x="{xs:.1f}" y="{y_top:.1f}" width="{max(p.X(intr + ext) - xs, 2):.1f}" height="{bh:.1f}" rx="2" fill="{C2}"><title>Extrinsic ${ext:.2f}</title></rect>')
        p.add(f'<text x="{p.p["l"] - 6}" y="{y_top + bh / 2 + 4:.1f}" text-anchor="end" class="lb" fill="{INK}">{esc(name)}</text>')
        p.add(f'<text x="{p.X(prem) + 5:.1f}" y="{y_top + bh / 2 + 4:.1f}" class="ax">${prem:.2f}</text>')
    return figure("What the premium is made of, at 10:00 CT", p.svg("Stacked bars: the 590 call is mostly intrinsic value, the 600 and 608 calls are all extrinsic."),
                  "With SPY at 600 and five hours left. Blue is intrinsic (how far in the money), gold is extrinsic (time and uncertainty). The out-of-the-money call is all extrinsic, so by 3:00 it has to go to zero unless the stock moves.",
                  legend=[("Intrinsic", C1), ("Extrinsic", C2)])


def chart_delta():
    xs = [594 + i * 0.1 for i in range(0, 121)]
    times = [(6.5, "6.5 hours left", C1), (1, "1 hour left", C2), (10 / 60, "10 minutes left", C3)]
    p = Plot(594, 606, 0, 1)
    p.grid_y([0, 0.25, 0.5, 0.75, 1], lambda v: f"{v:.2f}")
    p.ticks_x([(594, "594"), (597, "597"), (600, "600"), (603, "603"), (606, "606")])
    series = []
    for h, name, c in times:
        pts = [(s, delta(s, 600, h)) for s in xs]
        p.line(pts, c)
        series.append({"name": name, "color": c, "fmt": "", "v": [round(y, 2) for _, y in pts[::4]]})
    hover = hv(p, xs[0], xs[::4][-1], {"x": [f"{s:.1f}" for s in xs[::4]], "xname": "SPY", "series": series})
    return figure("Delta of a 600 call: the same strike, three times of day", p.svg("Delta versus SPY price; with 10 minutes left the curve is nearly a vertical step at 600."),
                  "Delta is how much the premium moves per $1 in SPY. With hours left it changes gently. With minutes left it jumps from near 0 to near 1 across a dollar or two: that steepness is gamma.",
                  hover=hover, legend=[(n, c) for _, n, c in times])


def chart_iv():
    rows = [("Quiet day, 12% IV", bs(600, 600, 6.5, 0.12)), ("Event morning, 25% IV", bs(600, 600, 6.5, 0.25)),
            ("After the news, 14% IV", bs(600, 600, 5, 0.14))]
    p = Plot(0, 4, 0, 3, h=150, pad=dict(l=140, r=40, b=26, t=8))
    p.ticks_x([(0, "$0"), (1, "$1"), (2, "$2"), (3, "$3"), (4, "$4")])
    for v in range(5):
        p.add(f'<line x1="{p.X(v):.1f}" x2="{p.X(v):.1f}" y1="{p.p["t"]}" y2="{p.h - p.p["b"]}" stroke="{LINE}"/>')
    for i, (name, v) in enumerate(rows):
        y, bh = p.Y(2.75 - i), p.Y(0) - p.Y(0.55)
        p.add(f'<rect x="{p.X(0):.1f}" y="{y:.1f}" width="{p.X(v) - p.X(0):.1f}" height="{bh:.1f}" rx="2" fill="{C2}"><title>{esc(name)}: ${v:.2f}</title></rect>')
        p.add(f'<text x="{p.p["l"] - 6}" y="{y + bh / 2 + 4:.1f}" text-anchor="end" class="lb" fill="{INK}">{esc(name)}</text>')
        p.add(f'<text x="{p.X(v) + 5:.1f}" y="{y + bh / 2 + 4:.1f}" class="ax">${v:.2f}</text>')
    return figure("The same 600 call, priced on three different mornings", p.svg("Bar chart of an at-the-money call's premium at 12%, 25% and 14% implied volatility."),
                  "SPY at 600 each time. On an event morning the same contract costs about twice as much. Once the news is out (here 10:00 CT, volatility back to 14%), the price can drop sharply even if SPY hasn't moved: the IV crush.")


def chart_otm():
    S, h = 600, 5
    Ks = [600, 602, 604, 606, 608, 610]
    p = Plot(0, len(Ks), 0, 60, h=200, pad=dict(l=34, b=44))
    p.grid_y([0, 20, 40, 60], lambda v: f"{v:g}%")
    bw = (p.X(1) - p.X(0)) * 0.62
    for i, K in enumerate(Ks):
        pr, pi = bs(S, K, h), 100 * p_itm(S, K, h)
        cx = p.X(i + 0.5)
        p.add(f'<rect x="{cx - bw / 2:.1f}" y="{p.Y(pi):.1f}" width="{bw:.1f}" height="{p.Y(0) - p.Y(pi):.1f}" rx="3" fill="{C1}"><title>{K} call: ${pr:.2f}, model chance to finish in the money {pi:.0f}%</title></rect>')
        p.add(f'<text x="{cx:.1f}" y="{p.Y(pi) - 5:.1f}" text-anchor="middle" class="ax">{pi:.0f}%</text>')
        p.add(f'<text x="{cx:.1f}" y="{p.h - p.p["b"] + 14}" text-anchor="middle" class="lb" fill="{INK}">{K}</text>')
        p.add(f'<text x="{cx:.1f}" y="{p.h - p.p["b"] + 28}" text-anchor="middle" class="ax">${pr:.2f}</text>')
    return figure("Cheaper strikes, smaller chances", p.svg("Model chance to finish in the money falls from 50% at the 600 strike to about 2% at 610."),
                  "Calls at 10:00 CT with SPY at 600. Bars: the model's chance the call finishes in the money at 3:00. Under each strike: its price. The $0.04 contract is cheap because about 98 times in 100 it expires worthless.")


def chart_spread_tax():
    rows = [("Index, penny-wide: 1.40 / 1.42", 1.40, 1.42), ("Wider: 1.40 / 1.60", 1.40, 1.60), ("Thin cheap strike: 0.05 / 0.10", 0.05, 0.10)]
    p = Plot(0, 60, 0, 3, h=150, pad=dict(l=172, b=26, t=8, r=30))
    p.ticks_x([(0, "0%"), (20, "20%"), (40, "40%"), (60, "60%")])
    for v in (0, 20, 40, 60):
        p.add(f'<line x1="{p.X(v):.1f}" x2="{p.X(v):.1f}" y1="{p.p["t"]}" y2="{p.h - p.p["b"]}" stroke="{LINE}"/>')
    for i, (name, bid, ask) in enumerate(rows):
        tax = 100 * (ask - bid) / ask
        y, bh = p.Y(2.75 - i), p.Y(0) - p.Y(0.55)
        p.add(f'<rect x="{p.X(0):.1f}" y="{y:.1f}" width="{max(p.X(tax) - p.X(0), 3):.1f}" height="{bh:.1f}" rx="2" fill="{C2}"><title>{esc(name)}: {tax:.1f}% lost to the spread</title></rect>')
        p.add(f'<text x="{p.p["l"] - 6}" y="{y + bh / 2 + 4:.1f}" text-anchor="end" class="lb" fill="{INK}">{esc(name)}</text>')
        p.add(f'<text x="{p.X(tax) + 5:.1f}" y="{y + bh / 2 + 4:.1f}" class="ax">{tax:.1f}%</text>')
    return figure("Lost to the spread on a round trip", p.svg("Bar chart: a penny-wide spread costs 1.4%, a 20-cent spread 12.5%, a 5-cent spread on a 10-cent option 50%."),
                  "Buy at the ask, sell straight back at the bid, nothing else changes: this is the loss, as a percent of what you paid. The contract has to gain that much before you are even.",
                  tag="Example · invented quotes")


def chart_two_clocks():
    xs = [i / 10 for i in range(0, 56)]  # 8:30 -> 2:00
    S = lambda t: 600 + 2.4 * t / 6.5
    K = 603
    o0 = bs(600, K, 6.5)
    u = [(t, 100 * (S(t) / 600 - 1)) for t in xs]
    o = [(t, 100 * (bs(S(t), K, 6.5 - t) / o0 - 1)) for t in xs]
    p = Plot(0, 5.5, -60, 10)
    p.grid_y([-60, -40, -20, 0, 10], lambda v: f"{v:+g}%" if v else "0%")
    p.ticks_x([(0, "8:30"), (1.5, "10:00"), (3.5, "12:00"), (5.5, "2:00")])
    p.baseline(0)
    p.line(u, C1)
    p.line(o, C2)
    p.label(5.4, u[-1][1], f"SPY {u[-1][1]:+.2f}%", anchor="end", dy=-8)
    p.label(5.4, o[-1][1], f"603 call {o[-1][1]:+.0f}%", anchor="end", dy=16)
    hover = hv(p, xs[0], xs[::2][-1], {"x": [ct_label(t) for t in xs[::2]], "series": [
        {"name": "SPY", "color": C1, "fmt": "%", "v": [round(v, 2) for _, v in u[::2]]},
        {"name": "603 call", "color": C2, "fmt": "%", "v": [round(v, 1) for _, v in o[::2]]}]})
    fig = figure("Right direction, losing contract", p.svg("SPY grinds up about a third of a percent while a 603 call loses more than half its value."),
                 f"SPY climbs steadily from 600.00 to {S(5.5):.2f} by 2:00 CT. The 603 call, bought at ${o0:.2f} at the open, is worth ${bs(S(5.5), K, 1):.2f}: the move was real, but too small and too slow for the time it had.",
                 hover=hover, legend=[("SPY, % change", C1), ("603 call, % change", C2)])
    return fig, (S(5.5), o0, bs(S(5.5), K, 1))


def chart_spy_day(state, d):
    simple = json.loads((state / f"simple-{d}.json").read_text())["bars"]["SPY"]
    lv = json.loads((state / f"levels-{d}.json").read_text())["SPY"] if (state / f"levels-{d}.json").exists() else {}
    bars = [(datetime.strptime(b[0], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc), *map(float, b[1:6])) for b in simple]
    t0 = bars[0][0]
    xs = [((b[0] - t0).total_seconds() / 3600 + 5 / 60) for b in bars]
    closes = [b[4] for b in bars]
    pv = v = 0.0
    vw = []
    for b in bars:
        pv += (b[2] + b[3] + b[4]) / 3 * b[5]
        v += b[5]
        vw.append(pv / v)
    vals = closes + vw + [x for x in lv.values()]
    lo, hi = min(vals) - 1, max(vals) + 1
    p = Plot(0, 6.5, lo, hi, h=250, pad=dict(l=40, r=74))
    step = 2 if hi - lo < 16 else 4
    p.grid_y([round(lo) + i for i in range(0, int(hi - lo) + 1) if (round(lo) + i) % step == 0])
    p.ticks_x(hours_ticks())
    names = {"PDH": "Prior-day high", "PDC": "Prior close", "PDL": "Prior-day low", "PMH": "Premarket high", "PML": "Premarket low"}
    placed = []
    for k, px in sorted(lv.items(), key=lambda kv: -kv[1]):
        y = p.Y(px)
        p.add(f'<line x1="{p.p["l"]}" x2="{p.w - p.p["r"]}" y1="{y:.1f}" y2="{y:.1f}" stroke="{MUTED}" stroke-width="1" stroke-dasharray="3,3"/>')
        ly = y + 3.5
        while any(abs(ly - q) < 10 for q in placed):
            ly += 10
        placed.append(ly)
        p.add(f'<text x="{p.w - p.p["r"] + 4}" y="{ly:.1f}" class="ax">{k} {px:.2f}</text>')
    p.line(list(zip(xs, vw)), C2, width=2, dash="5,3")
    p.line(list(zip(xs, closes)), C1)
    hover = hv(p, xs[0], xs[-1], {"x": [ct_label(x) for x in xs], "series": [
        {"name": "SPY", "color": C1, "fmt": "$", "v": [round(c, 2) for c in closes]},
        {"name": "VWAP", "color": C2, "fmt": "$", "v": [round(c, 2) for c in vw]}]})
    day = datetime.fromisoformat(d).strftime("%a %-m/%-d")
    return figure(f"SPY on {day}: price, VWAP and the key levels", p.svg(f"SPY 5-minute closes on {d} with VWAP and prior-day and premarket levels."),
                  "Blue: SPY's 5-minute closes. Gold dashed: VWAP, rebuilt bar by bar from the open. Gray dashed: the prior-day high, close and low (PDH, PDC, PDL) and the premarket high and low (PMH, PML).",
                  tag=f"Real data · {day}", hover=hover, legend=[("SPY", C1), ("VWAP", C2)])


def chart_oi(state, d):
    oi = json.loads((state / f"oi-{d}.json").read_text())["SPY"]
    strikes = sorted(set(oi["call"]) | set(oi["put"]), key=float)
    mx = max(list(oi["call"].values()) + list(oi["put"].values()))
    p = Plot(-mx, mx, 0, len(strikes), h=40 + 26 * len(strikes), pad=dict(l=14, r=14, t=24, b=10))
    mid = p.X(0)
    p.add(f'<text x="{p.X(-mx / 2):.1f}" y="14" text-anchor="middle" class="lb" fill="{INK}">Calls</text>')
    p.add(f'<text x="{p.X(mx / 2):.1f}" y="14" text-anchor="middle" class="lb" fill="{INK}">Puts</text>')
    for i, k in enumerate(reversed(strikes)):
        y = p.p["t"] + i * 26 + 4
        c, pu = oi["call"].get(k, 0), oi["put"].get(k, 0)
        gap = 22
        cw = (mid - gap - p.p["l"] - 40) * c / mx
        pw = (p.w - p.p["r"] - mid - gap - 40) * pu / mx
        p.add(f'<rect x="{mid - gap - cw:.1f}" y="{y:.1f}" width="{cw:.1f}" height="16" rx="2" fill="{C1}"><title>{k} calls: {c:,} open</title></rect>')
        p.add(f'<rect x="{mid + gap:.1f}" y="{y:.1f}" width="{pw:.1f}" height="16" rx="2" fill="{C2}"><title>{k} puts: {pu:,} open</title></rect>')
        p.add(f'<text x="{mid:.1f}" y="{y + 12:.1f}" text-anchor="middle" class="lb" fill="{INK}">{k}</text>')
        p.add(f'<text x="{mid - gap - cw - 4:.1f}" y="{y + 12:.1f}" text-anchor="end" class="ax">{c:,}</text>' if cw > 40 else
              f'<text x="{mid - gap - cw - 4:.1f}" y="{y + 12:.1f}" text-anchor="end" class="ax">{c:,}</text>')
        p.add(f'<text x="{mid + gap + pw + 4:.1f}" y="{y + 12:.1f}" class="ax">{pu:,}</text>')
    day = datetime.fromisoformat(d).strftime("%a %-m/%-d")
    return figure(f"SPY same-day open interest, {day}", p.svg("Mirror bar chart of call and put open interest by strike."),
                  "Contracts still open at each strike going into the day. Big numbers mark where many positions are tied to the price at 3:00; they don't say who is long or short.",
                  tag=f"Real data · {day}", legend=[("Calls", C1), ("Puts", C2)])


def chart_round_trip_life():
    # infographic: the life of a 0DTE trade, as a timeline strip
    steps = [("8:30", "Market opens", "a new set of same-day contracts"), ("Entry", "Buy at the ask", "pay the spread once"),
             ("Hold", "Two clocks run", "price moves, time decays"), ("Exit", "Sell at the bid", "pay the spread again"),
             ("3:00", "Expiry", "worth intrinsic value or nothing")]
    w, h = W, 74 * len(steps) + 6
    parts = []
    for i, (a, b, c) in enumerate(steps):
        y = 8 + i * 74
        parts.append(f'<circle cx="26" cy="{y + 20}" r="16" fill="#1c242e" stroke="{C2}" stroke-width="2"/>')
        parts.append(f'<text x="26" y="{y + 24}" text-anchor="middle" class="ax" fill="{INK}">{esc(a)}</text>')
        if i < len(steps) - 1:
            parts.append(f'<line x1="26" x2="26" y1="{y + 38}" y2="{y + 74}" stroke="{LINE}" stroke-width="2"/>')
        parts.append(f'<text x="54" y="{y + 18}" class="lb" fill="{INK}" style="font-size:14px">{esc(b)}</text>')
        parts.append(f'<text x="54" y="{y + 36}" class="ax">{esc(c)}</text>')
    svg = f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Timeline of a same-day option trade">' + "".join(parts) + "</svg>"
    return figure("The life of a same-day trade", svg, "Every 0DTE trade passes through these five steps, in this order.", tag="Infographic")


def chart_multiplier():
    cells = [("$2.00", "premium on the screen", "per share"), ("× 100", "shares per contract", "standard contract"),
             ("= $200", "cost of one contract", "plus fees"), ("× 3", "contracts", "= $600 at risk")]
    w, h = W, 176
    parts = []
    cw = (w - 12) / 2
    for i, (big, a, b) in enumerate(cells):
        x = 4 + (i % 2) * (cw + 4)
        y = 4 + (i // 2) * 86
        stroke = C2 if i == 2 else LINE
        parts.append(f'<rect x="{x:.1f}" y="{y}" width="{cw:.1f}" height="80" rx="8" fill="#1a222b" stroke="{stroke}" stroke-width="{2 if i == 2 else 1}"/>')
        parts.append(f'<text x="{x + cw / 2:.1f}" y="{y + 34}" text-anchor="middle" fill="{INK}" style="font-family:Georgia,serif;font-size:24px">{esc(big)}</text>')
        parts.append(f'<text x="{x + cw / 2:.1f}" y="{y + 54}" text-anchor="middle" class="lb" fill="{INK}">{esc(a)}</text>')
        parts.append(f'<text x="{x + cw / 2:.1f}" y="{y + 69}" text-anchor="middle" class="ax">{esc(b)}</text>')
    svg = f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="A $2.00 premium times 100 shares is $200 per contract; three contracts put $600 at risk.">' + "".join(parts) + "</svg>"
    return figure("Reading an option price", svg, "Quotes are per share. One contract is 100 shares, so multiply by 100 for the real cost, and by the number of contracts for the most a buyer can lose.", tag="Infographic")


def chart_vrp():
    S, h, priced, real = 600, 5, 0.15, 0.12
    Ks = [600, 602, 604, 606, 608, 610]
    p = Plot(0, len(Ks), 0, 100, h=200, pad=dict(l=38, b=44))
    p.grid_y([0, 25, 50, 75, 100], lambda v: f"{v:g}¢")
    bw = (p.X(1) - p.X(0)) * 0.62
    for i, K in enumerate(Ks):
        paid, worth = bs(S, K, h, priced), bs(S, K, h, real)
        v = 100 * worth / paid
        cx = p.X(i + 0.5)
        p.add(f'<rect x="{cx - bw / 2:.1f}" y="{p.Y(v):.1f}" width="{bw:.1f}" height="{p.Y(0) - p.Y(v):.1f}" rx="3" fill="{C1}"><title>{K} call: pay ${paid:.2f}, model value ${worth:.2f} ({v:.0f}¢ per $1)</title></rect>')
        p.add(f'<text x="{cx:.1f}" y="{p.Y(v) - 5:.1f}" text-anchor="middle" class="ax">{v:.0f}¢</text>')
        p.add(f'<text x="{cx:.1f}" y="{p.h - p.p["b"] + 14}" text-anchor="middle" class="lb" fill="{INK}">{K}</text>')
        p.add(f'<text x="{cx:.1f}" y="{p.h - p.p["b"] + 28}" text-anchor="middle" class="ax">${paid:.2f}</text>')
    yy = p.Y(100)
    p.add(f'<line x1="{p.p["l"]}" x2="{p.w - p.p["r"]}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{C2}" stroke-dasharray="4,3"/>')
    p.add(f'<text x="{p.w - p.p["r"]}" y="{yy - 4:.1f}" text-anchor="end" class="ax">fair: 100¢ per $1</text>')
    return figure("Average value per $1 paid, if moves come in smaller than priced", p.svg("Model: when realized volatility is 12% but options are priced at 15%, each $1 paid for a call is worth less than $1 on average, and far less for out-of-the-money strikes."),
                  "Calls at 10:00 CT with SPY at 600 (price under each strike). Assumes options are priced for 15% volatility but the actual moves are like 12%, a gap of the size the volatility risk premium has often been. On average, $1 of at-the-money calls is worth about 80¢; $1 of far out-of-the-money calls much less.",
                  tag="Model · illustrative")


def chart_spreadshare():
    S, h, spread = 600, 5, 0.02
    Ks = [600, 602, 604, 606, 608, 610]
    p = Plot(0, len(Ks), 0, 60, h=200, pad=dict(l=34, b=44))
    p.grid_y([0, 20, 40, 60], lambda v: f"{v:g}%")
    bw = (p.X(1) - p.X(0)) * 0.62
    for i, K in enumerate(Ks):
        mid = bs(S, K, h)
        ask = mid + spread / 2
        v = 100 * spread / ask
        cx = p.X(i + 0.5)
        p.add(f'<rect x="{cx - bw / 2:.1f}" y="{p.Y(v):.1f}" width="{bw:.1f}" height="{p.Y(0) - p.Y(v):.1f}" rx="3" fill="{C2}"><title>{K} call around ${mid:.2f}: a 2-cent spread is {v:.1f}% of the price</title></rect>')
        p.add(f'<text x="{cx:.1f}" y="{p.Y(v) - 5:.1f}" text-anchor="middle" class="ax">{v:.0f}%</text>')
        p.add(f'<text x="{cx:.1f}" y="{p.h - p.p["b"] + 14}" text-anchor="middle" class="lb" fill="{INK}">{K}</text>')
        p.add(f'<text x="{cx:.1f}" y="{p.h - p.p["b"] + 28}" text-anchor="middle" class="ax">${mid:.2f}</text>')
    return figure("A 2-cent spread, as a share of the price", p.svg("The same 2-cent spread is about 1% of an at-the-money call's price and about 40% of a 4-cent far out-of-the-money call."),
                  "Same SPY calls as the chart above, each with a 2-cent bid/ask spread. Paying it once in and once out costs the cheapest strike a large part of its price before anything else happens.",
                  tag="Model · invented spread")



# ---------------------------------------------------------------- 12/7: book chapters 4, 6-9, 11, 12, 14
def chart_chain():
    S, h = 600, 6.5
    Ks = [597, 598, 599, 600, 601, 602, 603]
    cols = [26, 74, 118, 180, 242, 290, 334]   # call bid, ask, Δ | strike | put bid, ask, Δ
    rh, top, w = 22, 40, W
    hgt = top + rh * len(Ks) + 8
    parts = [f'<text x="{(cols[0] + cols[2]) / 2:.0f}" y="12" text-anchor="middle" class="lb" fill="{C1}">CALLS</text>',
             f'<text x="{(cols[4] + cols[6]) / 2:.0f}" y="12" text-anchor="middle" class="lb" fill="{C2}">PUTS</text>']
    for x, lab in zip(cols, ["Bid", "Ask", "Delta", "Strike", "Bid", "Ask", "Delta"]):
        parts.append(f'<text x="{x}" y="30" text-anchor="middle" class="ax">{lab}</text>')
    for i, K in enumerate(Ks):
        y = top + i * rh
        if K < S:
            parts.append(f'<rect x="2" y="{y}" width="{cols[3] - 22}" height="{rh - 2}" rx="3" fill="{C1}" fill-opacity="0.12"/>')
        if K > S:
            parts.append(f'<rect x="{cols[3] + 20}" y="{y}" width="{w - cols[3] - 22}" height="{rh - 2}" rx="3" fill="{C2}" fill-opacity="0.12"/>')
        if K == S:
            parts.append(f'<rect x="2" y="{y}" width="{w - 4}" height="{rh - 2}" rx="3" fill="none" stroke="{MUTED}" stroke-dasharray="3,3"/>')
        c, pt = bs(S, K, h), bs(S, K, h, call=False)
        dc = delta(S, K, h)
        vals = [max(c - 0.01, 0.01), c + 0.01, dc, K, max(pt - 0.01, 0.01), pt + 0.01, dc - 1]
        for j, (x, v) in enumerate(zip(cols, vals)):
            txt = f"{v:g}" if j == 3 else (f"{v:.2f}" if j in (2, 6) else f"{v:.2f}")
            fill = INK if j == 3 else MUTED if j in (2, 6) else INK
            weight = ' style="font-weight:600"' if j == 3 else ""
            parts.append(f'<text x="{x}" y="{y + 14}" text-anchor="middle" class="lb" fill="{fill}"{weight}>{txt}</text>')
    svg = (f'<svg viewBox="0 0 {w} {hgt}" role="img" aria-label="A model options chain for SPY at 600: strikes 597 to 603 down the middle, call bid, ask and delta on the left, put bid, ask and delta on the right. In-the-money strikes are shaded.">'
           + "".join(parts) + "</svg>")
    return figure("A same-day SPY chain at the open", svg,
                  "SPY at 600 (dashed row). Shaded: in the money (calls below 600, puts above). Prices from the book's model with an invented 2-cent spread; a real chain adds volume, open interest and more columns.",
                  tag="Model · invented quotes")


def chart_em():
    S, sd = 600, 6.05          # one-day standard deviation in $, about VIX 16
    strad = 0.798 * sd
    lo, hi = S - strad, S + strad
    xs = [588 + i * 0.1 for i in range(241)]
    pdf = lambda x: npdf((x - S) / sd) / sd
    pts = [(x, pdf(x) * 100) for x in xs]
    top = max(y for _, y in pts) * 1.15
    p = Plot(588, 612, 0, top, h=190, pad=dict(l=14, b=30))
    p.ticks_x([(590, "590"), (lo, f"{lo:.1f}"), (600, "600"), (hi, f"{hi:.1f}"), (610, "610")])
    p.area([pt for pt in pts if pt[0] <= lo], 0, BAD, 0.30)
    p.area([pt for pt in pts if pt[0] >= hi], 0, BAD, 0.30)
    p.area([pt for pt in pts if lo <= pt[0] <= hi], 0, C1, 0.14)
    p.line(pts, C1)
    p.baseline(0)
    for x in (lo, hi):
        p.add(f'<line x1="{p.X(x):.1f}" x2="{p.X(x):.1f}" y1="{p.Y(0):.1f}" y2="{p.Y(top * 0.86):.1f}" stroke="{C2}" stroke-dasharray="4,3"/>')
    p.label(600, top * 0.40, "inside: 58%", anchor="middle")
    p.label(590.5, top * 0.62, "beyond", anchor="middle", color=MUTED)
    p.label(590.5, top * 0.62, "21%", anchor="middle", dy=13)
    p.label(609.5, top * 0.62, "beyond", anchor="middle", color=MUTED)
    p.label(609.5, top * 0.62, "21%", anchor="middle", dy=13)
    p.label(600, top * 0.93, f"straddle ${strad:.2f}: breakevens {lo:.1f} / {hi:.1f}", anchor="middle", color=C2)
    return figure("Where SPY might close, and the straddle's breakevens",
                  p.svg("Bell curve of SPY's close around 600. The 600 straddle costs about $4.83; SPY finishes beyond its breakevens about 42% of the time in the model."),
                  "Model: SPY at 600 at the open, implied volatility 16% (a typical one-day move of about 1%). The at-the-money straddle costs about $4.83, roughly 0.8 of that typical move.")


def chart_vix():
    rows = [(12, None), (16, None), (20, None), (30, None), (40, None)]
    p = Plot(0, 2.6, 0, len(rows), h=170, pad=dict(l=56, r=86, t=6, b=24))
    bh = (p.Y(0) - p.Y(1)) * 0.6
    for v in (0, 1, 2):
        x = p.X(v)
        p.add(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{p.p["t"]}" y2="{p.h - p.p["b"]}" stroke="{LINE}"/>')
        p.add(f'<text x="{x:.1f}" y="{p.h - p.p["b"] + 15}" text-anchor="middle" class="ax">{v}%</text>')
    for i, (vix, _) in enumerate(rows):
        m = vix / sqrt(252)
        yc = p.Y(len(rows) - i - 0.5)
        p.add(f'<rect x="{p.X(0):.1f}" y="{yc - bh / 2:.1f}" width="{p.X(m) - p.X(0):.1f}" height="{bh:.1f}" rx="3" fill="{C1}"><title>VIX {vix}: about {m:.2f}% a day</title></rect>')
        p.add(f'<text x="{p.p["l"] - 8}" y="{yc + 4:.1f}" text-anchor="end" class="lb" fill="{INK}">VIX {vix}</text>')
        p.add(f'<text x="{p.X(m) + 6:.1f}" y="{yc + 4:.1f}" class="ax">±{m:.2f}% · ${6 * m:.0f}</text>')
    return figure("VIX level and the typical one-day move it implies",
                  p.svg("VIX 12 implies about 0.76% a day, VIX 16 about 1%, VIX 20 about 1.26%, VIX 30 about 1.9%, VIX 40 about 2.5%."),
                  "VIX ÷ √252 (about 16) gives a typical one-day move as a percent; the dollar figure is for SPY at 600. About two days in three would fall inside it if moves followed the usual bell curve.",
                  tag="Arithmetic")


def chart_event():
    S, iv, ev = 600, 0.15, 0.005    # event: an extra 0.5% one-off move at 1:00 CT
    xs = [i / 20 for i in range(0, 131)]
    strad = lambda var: 0.798 * S * sqrt(var)
    base = lambda x: iv ** 2 * (6.5 - x) / YEAR_HOURS
    norm = [(x, strad(base(x))) for x in xs]
    fed = [(x, strad(base(x) + (ev ** 2 if x < 4.5 else 0))) for x in xs]
    p = Plot(0, 6.5, 0, 6)
    p.grid_y([0, 2, 4, 6], lambda v: f"${v:g}")
    p.ticks_x([(0, "8:30"), (1.5, "10:00"), (3.5, "12:00"), (4.5, "1:00"), (6.5, "3:00")])
    p.add(f'<line x1="{p.X(4.5):.1f}" x2="{p.X(4.5):.1f}" y1="{p.Y(6):.1f}" y2="{p.Y(0):.1f}" stroke="{MUTED}" stroke-dasharray="3,3"/>')
    p.label(4.55, 5.6, "Fed decision", color=MUTED)
    p.line(norm, C1)
    p.line([pt for pt in fed if pt[0] < 4.5], C2)
    p.line([pt for pt in fed if pt[0] >= 4.5], C2)
    a, b = fed[89], fed[90]
    p.add(f'<line x1="{p.X(4.5):.1f}" x2="{p.X(4.5):.1f}" y1="{p.Y(a[1]):.1f}" y2="{p.Y(b[1]):.1f}" stroke="{C2}" stroke-width="2" stroke-dasharray="2,2"/>')
    p.label(4.45, (a[1] + b[1]) / 2, f"−${a[1] - b[1]:.2f} at once", anchor="end", dy=4)
    hover = hv(p, xs[0], xs[::2][-1], {"x": [ct_label(x) for x in xs[::2]], "series": [
        {"name": "Fed day", "color": C2, "fmt": "$", "v": [round(y, 2) for _, y in fed[::2]]},
        {"name": "ordinary day", "color": C1, "fmt": "$", "v": [round(y, 2) for _, y in norm[::2]]}]})
    return figure("600 straddle through the day, SPY pinned at 600",
                  p.svg("On a model Fed day the straddle costs more all morning, then drops by about a dollar at 1:00 when the decision is out, even though SPY didn't move."),
                  "Model: 15% implied volatility on both days; the Fed day adds an expected 0.5% one-off move at 1:00 CT. The stock never moves, so every change is time and the event leaving the price.",
                  hover=hover, legend=[("Fed day", C2), ("ordinary day", C1)])


def chart_vertical():
    c600, c602 = bs(600, 600, 6.5), bs(600, 602, 6.5)
    debit = round(c600 - c602, 2)
    prem = round(c600, 2)
    xs = [594 + i * 0.1 for i in range(121)]
    single = [(s, max(s - 600, 0) - prem) for s in xs]
    vert = [(s, min(max(s - 600, 0), 2) - debit) for s in xs]
    p = Plot(594, 606, -3, 4, h=200, pad=dict(l=32))
    p.grid_y([-3, -2, -1, 0, 1, 2, 3, 4], lambda v: f"{v:+g}" if v else "0")
    p.ticks_x([(594, "594"), (600, "600"), (602, "602"), (606, "606")])
    p.baseline(0)
    p.line(single, C1)
    p.line(vert, C2)
    p.label(605.8, single[-1][1], "600 call", anchor="end", dy=-7)
    p.label(601.9, 2 - debit, f"spread max +${2 - debit:.2f}", anchor="end", dy=-7)
    p.label(594.2, -prem, f"call: max −${prem:.2f}", dy=15)
    p.label(594.2, -debit, f"spread: max −${debit:.2f}", dy=-7)
    hover = hv(p, xs[0], xs[::2][-1], {"x": [f"{s:.1f}" for s in xs[::2]], "xname": "SPY at 3:00", "series": [
        {"name": "600 call", "color": C1, "fmt": "$+", "v": [round(y, 2) for _, y in single[::2]]},
        {"name": "600/602 spread", "color": C2, "fmt": "$+", "v": [round(y, 2) for _, y in vert[::2]]}]})
    return figure("One call vs. a call spread, at expiration",
                  p.svg(f"The 600 call costs ${prem:.2f} and has open-ended gains; the 600/602 spread costs ${debit:.2f}, can lose at most that and make at most ${2 - debit:.2f}."),
                  f"Per share, bought at the open from the book's model: the 600 call for ${prem:.2f}; the spread (buy 600, sell 602) for ${debit:.2f}. The spread loses less below 600 and stops gaining above 602.",
                  tag="Model · at expiry", hover=hover, legend=[("600 call", C1), ("600/602 spread", C2)])


def chart_settle():
    rows = [("SPY 600 call", "SPY closes 603", "you buy 100 shares at $600", "= $60,000 of SPY"),
            ("SPX 6000 call", "SPX closes 6030", "you receive (6030 − 6000) × $100", "= $3,000 in cash")]
    parts, y = [], 4
    for i, (a, b, c, d) in enumerate(rows):
        col = C1 if i == 0 else C2
        parts.append(f'<rect x="4" y="{y}" width="{W - 8}" height="84" rx="8" fill="#1a222b" stroke="{LINE}"/>')
        parts.append(f'<rect x="4" y="{y}" width="4" height="84" rx="2" fill="{col}"/>')
        parts.append(f'<text x="18" y="{y + 22}" class="lb" fill="{INK}" style="font-weight:600">{esc(a)}</text>')
        parts.append(f'<text x="{W - 14}" y="{y + 22}" text-anchor="end" class="ax">{esc(b)}</text>')
        parts.append(f'<text x="18" y="{y + 46}" class="lb" fill="{INK}">{esc(c)}</text>')
        parts.append(f'<text x="18" y="{y + 68}" fill="{INK}" style="font-family:Georgia,serif;font-size:18px">{esc(d)}</text>')
        y += 92
    svg = f'<svg viewBox="0 0 {W} {y}" role="img" aria-label="An in-the-money SPY 600 call at expiration becomes 100 shares costing $60,000; an in-the-money SPX 6000 call pays $3,000 in cash.">' + "".join(parts) + "</svg>"
    return figure("What one in-the-money contract becomes", svg,
                  "SPY options settle in shares, so the account needs the full cost of 100 shares (or the broker closes the position first). SPX options settle in cash: only the in-the-money amount changes hands.",
                  tag="Infographic")


def streak_prob(n, q, k):
    dp, hit = [1.0] + [0.0] * (k - 1), 0.0
    for _ in range(n):
        nd = [0.0] * k
        for r, pv in enumerate(dp):
            nd[0] += pv * (1 - q)
            if r + 1 >= k:
                hit += pv * q
            else:
                nd[r + 1] += pv * q
        dp = nd
    return hit


def chart_streak():
    ks = list(range(3, 11))
    p = Plot(0, len(ks), 0, 100, h=190, pad=dict(l=38, b=34))
    p.grid_y([0, 25, 50, 75, 100], lambda v: f"{v:g}%")
    bw = (p.X(1) - p.X(0)) * 0.62
    for i, k in enumerate(ks):
        v = 100 * streak_prob(100, 0.6, k)
        cx = p.X(i + 0.5)
        p.add(f'<rect x="{cx - bw / 2:.1f}" y="{p.Y(v):.1f}" width="{bw:.1f}" height="{p.Y(0) - p.Y(v):.1f}" rx="3" fill="{C1}"><title>{k}+ losers in a row: {v:.1f}%</title></rect>')
        p.add(f'<text x="{cx:.1f}" y="{p.Y(v) - 5:.1f}" text-anchor="middle" class="ax">{v:.0f}%</text>')
        p.add(f'<text x="{cx:.1f}" y="{p.h - p.p["b"] + 14}" text-anchor="middle" class="lb" fill="{INK}">{k}</text>')
    p.add(f'<text x="{(p.p["l"] + p.w - p.p["r"]) / 2:.0f}" y="{p.h - 4}" text-anchor="middle" class="ax">losers in a row (or more)</text>')
    return figure("Chance of at least one losing streak in 100 trades",
                  p.svg("With a 40% win rate, a streak of 5 losers happens in about 98% of 100-trade runs, 8 in about half, 10 in about one in five."),
                  "Each trade independently wins 4 times in 10. Calculated exactly, not simulated. Streaks this long need no change in skill or luck, only enough trades.",
                  tag="Math")


def chart_recover():
    losses = [10, 25, 50, 75, 90]
    p = Plot(0, 1000, 0, len(losses), h=180, pad=dict(l=64, r=40, t=6, b=24))
    bh = (p.Y(0) - p.Y(1)) * 0.6
    for v in (0, 250, 500, 750, 1000):
        x = p.X(v)
        p.add(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{p.p["t"]}" y2="{p.h - p.p["b"]}" stroke="{LINE}"/>')
        p.add(f'<text x="{x:.1f}" y="{p.h - p.p["b"] + 15}" text-anchor="middle" class="ax">+{v}%</text>')
    for i, L in enumerate(losses):
        need = 100 * (1 / (1 - L / 100) - 1)
        yc = p.Y(len(losses) - i - 0.5)
        p.add(f'<rect x="{p.X(0):.1f}" y="{yc - bh / 2:.1f}" width="{max(p.X(need) - p.X(0), 2):.1f}" height="{bh:.1f}" rx="3" fill="{C2}"><title>down {L}%: needs +{need:.0f}%</title></rect>')
        p.add(f'<text x="{p.p["l"] - 8}" y="{yc + 4:.1f}" text-anchor="end" class="lb" fill="{INK}">down {L}%</text>')
        tx = p.X(need) + 6
        anchor = "start"
        if tx > p.w - 40:
            tx, anchor = p.X(need) - 6, "end"
        p.add(f'<text x="{tx:.1f}" y="{yc + 4:.1f}" text-anchor="{anchor}" class="lb" fill="{INK if anchor == "start" else "#141a21"}">+{need:.0f}%</text>')
    return figure("Gain needed to get back to even",
                  p.svg("Down 10% needs +11%; down 25% needs +33%; down 50% needs +100%; down 75% needs +300%; down 90% needs +900%."),
                  "The gain needed is measured on what's left, so it grows much faster than the loss.", tag="Arithmetic")


def chart_journal():
    rows = [("Two clocks", 9, -31), ("Wrong direction", 6, -48), ("Late entry", 4, -27), ("The spread", 3, -12)]
    p = Plot(0, 10, 0, len(rows), h=170, pad=dict(l=104, r=60, t=6, b=24))
    bh = (p.Y(0) - p.Y(1)) * 0.6
    for v in (0, 5, 10):
        x = p.X(v)
        p.add(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{p.p["t"]}" y2="{p.h - p.p["b"]}" stroke="{LINE}"/>')
        p.add(f'<text x="{x:.1f}" y="{p.h - p.p["b"] + 15}" text-anchor="middle" class="ax">{v}</text>')
    for i, (name, n, avg) in enumerate(rows):
        yc = p.Y(len(rows) - i - 0.5)
        p.add(f'<rect x="{p.X(0):.1f}" y="{yc - bh / 2:.1f}" width="{p.X(n) - p.X(0):.1f}" height="{bh:.1f}" rx="3" fill="{C3}"><title>{name}: {n} losers, average {avg}%</title></rect>')
        p.add(f'<text x="{p.p["l"] - 8}" y="{yc + 4:.1f}" text-anchor="end" class="lb" fill="{INK}">{name}</text>')
        p.add(f'<text x="{p.X(n) + 6:.1f}" y="{yc + 4:.1f}" class="ax">{n} · avg {avg}%</text>')
    return figure("Losers by cause, from an invented journal",
                  p.svg("Invented example: 22 losing trades tagged two clocks 9, wrong direction 6, late entry 4, the spread 3; wrong direction cost the most per trade."),
                  "Invented numbers for illustration. Here the most common cause (two clocks) isn't the most expensive one (wrong direction, −48% on average).",
                  tag="Example · invented")


def chart_hedge():
    h = 3.0   # noon: three hours left
    xs = [597 + i * 0.1 for i in range(61)]
    short = [(s, 100 * (delta(s, 600, h) - delta(600, 600, h))) for s in xs]
    long_ = [(s, -y) for s, y in short]
    p = Plot(597, 603, -50, 50, h=200, pad=dict(l=36))
    p.grid_y([-50, -25, 0, 25, 50], lambda v: f"{v:+g}" if v else "0")
    p.ticks_x([(597, "597"), (600, "600"), (603, "603")])
    p.baseline(0)
    p.line(short, C2)
    p.line(long_, C1)
    p.label(602.9, short[-1][1], "short options: buys", anchor="end", dy=16)
    p.label(602.9, long_[-1][1], "long options: sells", anchor="end", dy=-8)
    hover = hv(p, xs[0], xs[::2][-1], {"x": [f"{s:.1f}" for s in xs[::2]], "xname": "SPY", "series": [
        {"name": "short-option hedger", "color": C2, "fmt": "", "v": [round(y, 1) for _, y in short[::2]]},
        {"name": "long-option hedger", "color": C1, "fmt": "", "v": [round(y, 1) for _, y in long_[::2]]}]})
    return figure("Shares a hedger trades per 600 call as SPY moves",
                  p.svg("A dealer short one 600 call buys about 28 shares as SPY rises from 600 to 603 at noon, and sells as it falls; a dealer long the call does the opposite."),
                  "Model at noon, 3 hours left, 15% implied volatility, starting hedged at SPY 600. Shares bought (+) or sold (−) to stay hedged, per contract. Same-day options need the biggest adjustments.",
                  hover=hover, legend=[("dealer short the call", C2), ("dealer long the call", C1)])


# ---------------------------------------------------------------- inject
def inject(path, charts):
    s = path.read_text()
    for name, html in charts.items():
        pat = re.compile(rf"<!--chart:{re.escape(name)}-->.*?<!--/chart-->", re.S)
        if not pat.search(s):
            raise SystemExit(f"{path.name}: no marker for {name}")
        s = pat.sub(lambda m: f"<!--chart:{name}-->{html}<!--/chart-->", s)
    path.write_text(s)
    print(f"[charts] {path.name}: {', '.join(charts)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", help="clerk state dir with SPY bars/levels/oi for Issue 05")
    ap.add_argument("--day", default="2026-12-04")
    ap.add_argument("--oi-day", default="2026-12-03")
    a = ap.parse_args()

    call = chart_payoff(call=True, small=True)
    put = chart_payoff(call=False, small=True)
    long_c = chart_payoff(call=True, small=True)
    short_c = chart_payoff(call=True, short=True, small=True)
    two, _ = chart_two_clocks()

    charts = {
        "callput": chart_payoff_pair(call, put, "Bought for $2.00 a share each, held to expiration. The call pays when SPY finishes above 602, the put below 598. In between, both lose some or all of the $2.00.", "Call vs put at expiration"),
        "multiplier": chart_multiplier(),
        "moneyness": chart_moneyness(),
        "life": chart_round_trip_life(),
        "split": chart_value_split(),
        "payoff": chart_payoff(call=True)[0],
        "delta": chart_delta(),
        "decay": chart_decay(),
        "iv": chart_iv(),
        "otm": chart_otm(),
        "buysell": chart_payoff_pair(long_c, short_c, "Same contract, opposite sides. The buyer's loss stops at the $2.00 paid; the writer's keeps growing as SPY rises.", "Buyer vs writer of the 600 call"),
        "tax": chart_spread_tax(),
        "chain": chart_chain(),
        "twoclocks": two,
        "em": chart_em(),
        "vix": chart_vix(),
        "event": chart_event(),
        "vertical": chart_vertical(),
        "settle": chart_settle(),
        "streak": chart_streak(),
        "recover": chart_recover(),
        "journal": chart_journal(),
        "hedge": chart_hedge(),
        "vrp": chart_vrp(),
        "spreadshare": chart_spreadshare(),
    }
    if a.state:
        st = Path(a.state)
        charts["spyday"] = chart_spy_day(st, a.day)
        charts["oi"] = chart_oi(st, a.oi_day)
    # 12/7: each chart goes wherever its marker is, so renumbering chapters can't break this
    used = set()
    for path in sorted(ROOT.glob("tape-notes-[0-9][0-9].html")):
        names = [n for n in re.findall(r"<!--chart:([a-z]+)-->", path.read_text()) if n in charts]
        if names:
            inject(path, {n: charts[n] for n in names})
            used.update(names)
    missing = set(charts) - used
    if missing:
        raise SystemExit(f"charts with no marker anywhere: {sorted(missing)}")

if __name__ == "__main__":
    main()
