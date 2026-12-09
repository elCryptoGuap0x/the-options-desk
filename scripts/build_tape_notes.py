#!/usr/bin/env python3
"""
build_tape_notes.py -- writes every Tape Notes issue and the index from one source.

Added 12/7 (user: "read them as if you're just getting into 0DTE" -> "do all
of it now"). The issues were separate hand-written pages in an order that
didn't work for beginners (Greeks before "what is a strike"). Now every issue's
text lives here, in reading order, and this script writes:

    tape-notes-01.html ... tape-notes-NN.html   one per issue
    tape-notes-index.html                         the Learn hub
    tape-notes.html                               old Issue 00 URL -> redirect to the hub

Charts go in as <!--chart:NAME--> markers; run scripts/tape_notes_charts.py
afterwards to draw them. Shared styles: tape-notes.css, tape-notes-charts.css;
hover: tape-notes-charts.js.

Rules for every issue (CLAUDE.md): education only -- how things work, never
what to trade. No setups, signals or instructions ("do X"); explain instead.
Plain language; define every term the first time it's used.

Add a monthly issue: append to ISSUES, add its charts to tape_notes_charts.py,
run both scripts, update tape-notes-plan.md.

Usage: python3 scripts/build_tape_notes.py && python3 scripts/tape_notes_charts.py --state DIR
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def T(w):
    return f'<span class="term">{w}</span>'


def C(name):
    return f"  <!--chart:{name}--><!--/chart-->"


def box(text, label="Yield"):
    return f'  <div class="box"><b>{label}:</b> {text}</div>'


def P(*paras):
    return "\n".join(f"  <p>{p}</p>" for p in paras)


def UL(*items):
    return "  <ul>\n" + "\n".join(f"    <li>{i}</li>" for i in items) + "\n  </ul>"


def LV(*rows):
    return '  <div class="lv">\n' + "\n".join(f"    <div><span>{a}</span><span>{b}</span></div>" for a, b in rows) + "\n  </div>"


def page(kicker, h, *parts, h1=False):
    tag = "h1" if h1 else "h2"
    return (f'<article class="page">\n  <p class="kicker">{kicker}</p>\n  <{tag}>{h}</{tag}>\n'
            + "\n".join(parts) + "\n</article>")


def glossary(n, terms):
    rows = "\n".join(f"    <dt>{t}</dt><dd>{d}</dd>" for t, d in terms)
    return page(f"Glossary · Issue {n:02d}", "Terms from this issue", f'  <dl class="glossary">\n{rows}\n  </dl>')


NOT_ADVICE = "Education only: how the instrument works, not what to trade. Not advice."

# --------------------------------------------------------------------------
ISSUES = []

# ---------------------------------------------------------------- 01
ISSUES.append(dict(n=1, title="What you bought", blurb="Start here. What an option is: calls and puts, the strike, expiry, the premium, why one contract means 100 shares, opening and closing a trade, and the most you can lose.",
pages=[
 page("Tape Notes · 01", "What you bought",
  P("An option is a contract tied to a stock or fund. It is not a cheaper share of that stock: it has its own price, its own deadline, and it can go to zero while the stock barely moves.",
    "This is the first issue. It assumes you have never traded an option."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · The idea", "A contract about a price, with a deadline",
  P(f"An option gives its buyer the right, but not the obligation, to buy or sell 100 shares of something at a set price, the {T('strike')}, until a set date, the {T('expiration')}.",
    f"A {T('call')} is the right to <b>buy</b> at the strike. A {T('put')} is the right to <b>sell</b> at the strike. The thing the option is about (SPY, QQQ, a stock) is the {T('underlying')}."),
  LV(("<b>Call</b>, 600 strike", "the right to buy at 600"), ("<b>Put</b>, 600 strike", "the right to sell at 600"), ("Expiration", "the date the right ends"))),
 page("02 · Which way", "Calls want up, puts want down",
  C("callput"),
  P("If SPY ends above 600, the right to buy at 600 is worth something: you could buy below the market. If SPY ends below 600, the right to sell at 600 is worth something. Whichever side ends up worthless expires at zero."),
  box("the payoff only counts the price at expiry. Before then the option also carries time value, which Issue 02 covers.")),
 page("03 · The premium", "What you pay, and the 100-share multiplier",
  C("multiplier"),
  P(f"The price of an option is its {T('premium')}, quoted per share. One standard contract covers 100 shares, so a premium of $2.00 costs $200 per contract, plus any fees.",
    "Every price on an options screen is per share. Multiply by 100 for what actually leaves the account.")),
 page("04 · Strike and price", "In, at, or out of the money",
  C("moneyness"),
  P(f"A call is {T('in the money')} (ITM) when the stock is above its strike; a put when the stock is below it. The strike closest to the current price is {T('at the money')} (ATM). The rest are {T('out of the money')} (OTM): they have no value yet beyond time and possibility.")),
 page("05 · Opening and closing", "Four kinds of order",
  LV(("<b>Buy to open</b>", "you buy a contract and now own it"), ("<b>Sell to close</b>", "you sell it back and are out"),
     ("<b>Sell to open</b>", "you sell (write) a contract you don't own"), ("<b>Buy to close</b>", "you buy it back to end that obligation")),
  P("Most beginners buy to open and sell to close: they buy a call or put, then sell it later, hopefully for more. Almost nobody who buys an option actually uses it to buy or sell shares; they sell the contract itself.",
    f"Selling to open is called {T('writing')} an option. The writer collects the premium and takes on the obligation; Issue 02 shows why that can lose far more than the premium.")),
 page("06 · What you can lose", "In dollars, not percent",
  P("When you buy a call or put, the most you can lose is what you paid: premium × 100 × number of contracts, plus fees. A $2.00 contract bought 3 times can lose at most $600.",
    "That loss is common. A contract that finishes out of the money at expiry is worth nothing: −100%.",
    "If you hold an in-the-money contract to the very end, it can be exercised into 100 shares per contract. One SPY call at a 600 strike becomes about $60,000 of SPY. Brokers often sell such positions before the close if the account can't cover that."),
  box("buyers can lose up to 100% of what they paid. Writers who don't hedge can lose much more.")),
 page("07 · Before your first trade", "What brokers require",
  UL(f"<b>Approval.</b> Brokers grant options {T('trading levels')}. Buying calls and puts is usually a lower level than spreads, and selling uncovered options is the highest.",
     f"<b>The day-trading rule.</b> For years, four or more day trades in five business days made a US margin account a {T('pattern day trader')} account, which needed $25,000. On June 4, 2026 FINRA replaced that rule with {T('intraday margin')} standards: no day-trade count and no $25,000 minimum. Brokers have until October 20, 2027 to switch, so some still apply the old rule; check yours.",
     "<b>Cash accounts</b> were never subject to it, but you can only trade with settled cash; option trades settle the next business day."),
  P("Issue 02 is where the 0DTE part starts: what changes when the expiration is today."),
  '  <a class="next" href="tape-notes-02.html">Next: Issue 02 · The 0DTE clock →</a>'),
 glossary(1, [("Strike", "The price the option lets you buy at (call) or sell at (put)."), ("Expiration", "The date the option stops existing."),
  ("Call / put", "The right to buy / to sell 100 shares at the strike."), ("Underlying", "The stock or fund the option is about."),
  ("Premium", "The option's price, per share. ×100 for one contract."), ("In / at / out of the money", "Whether the option would be worth anything if it expired right now."),
  ("Writing", "Selling an option you don't own (sell to open)."), ("Trading levels", "Your broker's permission tiers for options."),
  ("Pattern day trader", "The old US rule: 4+ day trades in 5 business days in a margin account required $25,000. Replaced June 4, 2026; brokers may phase in until Oct 20, 2027."),
  ("Intraday margin", "The standard that replaced the pattern day trader rule in 2026: margin is checked during the day, not by counting day trades.")]),
]))

# ---------------------------------------------------------------- 02
ISSUES.append(dict(n=2, title="The 0DTE clock", blurb="What changes when the option expires today: intrinsic and extrinsic value, what happens at the bell, delta and gamma, time decay, implied volatility, and buyer vs. seller risk.",
pages=[
 page("Tape Notes · 02", "The 0DTE clock",
  P("“0DTE” means zero days to expiration: an option bought on the day it expires. SPY and QQQ list a new expiration every weekday, so every session has its own same-day contracts.",
    "Everything from Issue 01 still applies. What changes is speed: the contract has hours to live, not weeks."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · One session", "From the open to the bell", C("life"),
  P("A same-day SPY or QQQ contract trades for about six and a half hours, until the 3:00 PM CT close. At that moment it is worth only how far it is in the money, or nothing.")),
 page("02 · Two kinds of value", "Intrinsic and extrinsic",
  P(f"Premium = {T('intrinsic value')} + {T('extrinsic value')}. A 590 call with SPY at 600 is $10 in the money: that's intrinsic. Anything it costs above $10 is extrinsic, the price of time and uncertainty."),
  C("split"), box("at expiration, extrinsic value is always zero. On a 0DTE contract it has to disappear within hours.")),
 page("03 · At the bell", "What happens at 3:00 CT",
  UL("<b>Out of the money:</b> expires worthless. The buyer loses the whole premium.", "<b>In the money:</b> worth its intrinsic value, and can be exercised into shares (Issue 01, section 06; the details are in Issue 09).",
     "<b>Right at the strike:</b> a few cents decide between worth something and worth nothing."),
  C("payoff")),
 page("04 · Delta and gamma", "Why small moves cause big swings",
  P(f"{T('Delta')} is roughly how much the premium moves for each $1 the stock moves. At the money it's about 0.50; deep in the money near 1.00; far out of the money near 0.",
    f"{T('Gamma')} is how fast delta changes. With minutes left, the gap between “in” and “out” is tiny, so delta can jump from 0.2 to 0.8 on a small move."),
  C("delta")),
 page("05 · Theta", "Time decay speeds up into the close",
  P(f"{T('Theta')} is how much value an option loses as time passes, all else equal. For a same-day contract, all of its extrinsic value must reach zero by 3:00, so the decay is slow in the morning and steep in the last hour."),
  C("decay")),
 page("06 · Implied volatility", "The price of uncertainty",
  P(f"{T('Implied volatility')} (IV) is how big a move the market is pricing in. Before scheduled news (a Fed decision, inflation data) it rises, and options get more expensive. Once the news is out it usually drops: the {T('IV crush')}."),
  C("iv")),
 page("07 · Cheap contracts", "Why out-of-the-money options cost pennies",
  P("A far out-of-the-money contract is cheap because it will most likely expire worthless. The model below shows the chance of each call finishing in the money; the price under each bar is what the market charges for that chance."),
  C("otm"), box("a low price is not low risk. A $0.04 contract loses 100% as easily as a $4 one.")),
 page("08 · Buyer vs. writer", "Defined risk and undefined risk",
  C("buysell"),
  P("The buyer's loss stops at the premium. The writer of an uncovered call collects the premium but loses more for every dollar the stock rises above the strike."),
  '  <a class="next" href="tape-notes-03.html">Next: Issue 03 · The fill is a tax →</a>'),
 glossary(2, [("0DTE", "Zero days to expiration: the option expires today."), ("Intrinsic value", "How far in the money an option is right now."),
  ("Extrinsic value", "The rest of the premium: time and uncertainty. Zero at expiration."), ("Delta", "About how much the premium moves per $1 in the stock."),
  ("Gamma", "How fast delta changes. Highest near the strike on expiration day."), ("Theta", "Value lost to the passing of time."),
  ("Implied volatility", "The size of move the market is pricing in."), ("IV crush", "The drop in implied volatility after scheduled news.")]),
]))

# ---------------------------------------------------------------- 03
ISSUES.append(dict(n=3, title="The fill is a tax", blurb="Bid, ask, mid and last; why the spread is a cost you pay going in and again going out; what “size” on a quote means; limit vs. market orders.",
pages=[
 page("Tape Notes · 03", "The fill is a tax",
  P("Every trade has a hidden cost before the stock moves at all: the gap between the price you can buy at and the price you can sell at. On contracts that live a few hours, that gap is a big share of the whole price."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · Four prices", "Bid, ask, mid, last",
  LV(("<b>Bid</b> 1.40", "the most anyone will pay you right now"), ("<b>Ask</b> 1.42", "the least anyone will sell to you for"),
     ("<b>Mid</b> 1.41", "halfway between; not a price anyone has to honor"), ("<b>Last</b> 1.50", "the last trade; can be minutes old")),
  P(f"You buy at (or near) the ask and sell at (or near) the bid. The difference is the {T('spread')}. Apps often value your position at the mid or last, which can look better than what you could actually sell for.")),
 page("02 · The round trip", "You pay the spread twice",
  C("tax"),
  P("Buy at the ask and sell straight back at the bid, with nothing else changing: you lose the spread. As a share of what you paid, that's small on a busy index contract with a penny-wide quote and large on a cheap or thinly traded one.")),
 page("03 · Size", "How many contracts a quote is good for",
  P(f"Quotes come with {T('size')}: how many contracts are offered at that bid or ask. “1.40 × 50” means 50 contracts at 1.40. If the size is 1, the quote may vanish after one small order, and the next price can be noticeably worse."),
  LV(("1.40 × 50 / 1.42 × 60", "deep: many contracts at those prices"), ("1.40 × 1 / 1.42 × 1", "thin: one contract each side"))),
 page("04 · Order types", "Limit and market orders",
  UL(f"A {T('limit order')} sets the worst price you'll accept. It may not fill if the market moves away.",
     f"A {T('market order')} fills right away at whatever price is available, which on a thin or fast-moving contract can be well past the quote you saw.",
     "Fast markets can move the quote in seconds, so a limit at the old price may sit unfilled while the price walks away.")),
 page("05 · Getting out", "Exit prices can be worse than entry prices",
  P("The bid you saw when you bought isn't promised later. When a same-day contract is falling, buyers step back, sizes shrink, and the spread can widen exactly when you want to sell.",
    "Stop orders on options trigger on the option's own quote, which can jump around more than the stock does."),
  '  <a class="next" href="tape-notes-04.html">Next: Issue 04 · Two clocks →</a>'),
 glossary(3, [("Bid / ask", "Best price to sell at / buy at, right now."), ("Spread", "Ask minus bid: a cost paid on the way in and the way out."),
  ("Size", "How many contracts are available at a quoted price."), ("Limit order", "An order with a worst acceptable price."),
  ("Market order", "An order that fills immediately at whatever is available.")]),
]))

# --------------------------------------------------------------------------
# 12/7 (user: "7 chapters only?"): the book grew to 15 chapters. The seven
# chapters above keep their text; they were written as Issues 01-07, so they
# are renumbered here into book order (their "Issue NN" cross-references with
# them). New chapters below are written with their final numbers.
OLD_TO_NEW = {1: 1, 2: 2, 3: 3, 4: 5, 5: 10, 6: 13, 7: 15}
_REF = re.compile(r"(Issue|Tape Notes ·) 0([1-7])\b")
for _it in ISSUES:
    _it["n"] = OLD_TO_NEW[_it["n"]]
    _it["pages"] = [_REF.sub(lambda m: f"{m.group(1)} {OLD_TO_NEW[int(m.group(2))]:02d}",
                             re.sub(r'\s*<a class="next"[^>]*>.*?</a>', "", pg, flags=re.S)) for pg in _it["pages"]]


def MOCK(*rows):
    return '  <div class="mock-ticket">\n' + "\n".join(
        f'    <div class="mt-row"><span class="mt-lab">{a}</span><span class="mt-val">{b}</span></div>' for a, b in rows) + "\n  </div>"


# ---------------------------------------------------------------- 04 (new)
ISSUES.append(dict(n=4, title="Reading an options chain", blurb="The menu every broker shows: strikes, expirations, bid and ask, volume vs. open interest, and the greeks columns.",
pages=[
 page("Tape Notes · 04", "Reading an options chain",
  P(f"An {T('options chain')} is the menu: every strike and expiration for one stock or fund, with prices. It looks like a wall of numbers. This chapter goes through it one column at a time."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · The layout", "Strikes down the middle", C("chain"),
  P("Each row is a strike. Calls are on one side and puts on the other; many phone apps show one side at a time with a toggle. In-the-money strikes are often shaded, so the boundary between shaded and unshaded is roughly where the stock is trading.")),
 page("02 · Expirations", "The row of dates across the top",
  P("Above the strikes is a list of expiration dates. SPY and QQQ have one every weekday; the nearest is today's, the same-day (0DTE) contracts.",
    "The same strike costs more the further away its expiration, because it carries more time value (Chapter 2). In the book's model, with SPY at 600:"),
  LV(("600 call, expires today", "$2.26 at the open"), ("600 call, expires tomorrow", "$3.20"), ("600 call, expires in a week", "$5.06")),
  P("Notice the price doesn't double when the time doubles. Time value grows with the square root of the time left, so the last hours are the cheapest and fastest to disappear.")),
 page("03 · Price columns", "Bid, ask, last and change",
  P(f"Bid, ask and last work as in Chapter 3. The {T('change')} column compares the last price with the previous session's close.",
    "For a contract that expires today, a big negative change can simply be a night's time decay: yesterday the same contract had a day and a half to live. It isn't necessarily news.")),
 page("04 · Volume and open interest", "Today's trading vs. what's still open",
  LV(("<b>Volume</b>", "contracts traded so far today"), ("<b>Open interest</b>", "contracts still open as of last night's count")),
  P("On same-day contracts, volume is often many times the open interest, because most of today's trades open and close within the session and are never counted overnight.",
    "Neither number says who bought and who sold. A strike with heavy volume had a lot of trading, in both directions."),
  box("busy doesn't mean bullish or bearish. Every contract traded has a buyer and a seller.")),
 page("05 · The greeks columns", "Model estimates, not quotes",
  LV(("<b>IV</b>", "implied volatility: the move the price assumes (Chapter 2)"), ("<b>Delta</b>", "about how much the option moves per $1 in the stock"),
     ("<b>Gamma</b>", "how fast delta changes"), ("<b>Theta</b>", "value lost per day if nothing else changes"), (f"<b>{T('Vega')}</b>", "value change per 1-point change in IV")),
  P("These are calculated by the broker's model from the option's price, so two apps can show slightly different numbers for the same contract. Theta is quoted per day, which is awkward for a contract with a few hours left: it all happens today.")),
 glossary(4, [("Options chain", "The table of every strike and expiration with prices."), ("Change", "Last price vs. the previous session's close."),
  ("Volume", "Contracts traded today."), ("Open interest", "Contracts still open, counted overnight."),
  ("Vega", "How much an option's value changes when implied volatility moves 1 point.")]),
]))


# ---------------------------------------------------------------- 05-15
# 12/9 (user): the text of chapters 5-15 is sold in the full book, so it no
# longer lives in this public file. private/early_chapters.py (git-ignored)
# holds it; without that file each chapter is a stub of its title, blurb and
# glossary, which are public anyway (the free book's locked pages and glossary).
LOCKED_STUBS = [{'n': 5, 'title': 'Two clocks', 'blurb': 'Why the stock can move the way you expected and the option can still lose: size, speed and path, with a worked example.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 05</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Quote noise</dt><dd>An option\'s price moving a lot while the stock barely moves.</dd>\n    <dt>Time decay</dt><dd>See theta, Issue 02.</dd>\n  </dl>\n</article>']}, {'n': 6, 'title': 'The expected move', 'blurb': 'The forecast hidden in option prices: the straddle, how often the market beats it, VIX and VIX1D, and implied vs. realized volatility.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 06</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Straddle</dt><dd>An at-the-money call and put on the same strike and expiration.</dd>\n    <dt>Expected move</dt><dd>The size of move the straddle\'s price implies.</dd>\n    <dt>VIX</dt><dd>Cboe\'s 30-day implied volatility index for the S&P 500.</dd>\n    <dt>VIX1D</dt><dd>Cboe\'s one-day version of the VIX.</dd>\n    <dt>Realized volatility</dt><dd>How much the price actually moved.</dd>\n  </dl>\n</article>']}, {'n': 7, 'title': 'Event days', 'blurb': 'CPI, jobs and the Fed: why scheduled news raises same-day premium, and what happens to it the moment the news is out.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 07</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>CPI</dt><dd>Consumer Price Index, the monthly inflation report.</dd>\n    <dt>FOMC</dt><dd>The Fed committee that sets interest rates.</dd>\n    <dt>IV crush</dt><dd>The fall in implied volatility once an awaited event is over.</dd>\n  </dl>\n</article>']}, {'n': 8, 'title': 'Spreads', 'blurb': "Two options at once: how a vertical spread fixes both the most you can lose and the most you can make, and the writer's version.", 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 08</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Spread</dt><dd>Two or more options traded together. (Not the same as the bid/ask spread.)</dd>\n    <dt>Vertical spread</dt><dd>Same expiration, different strikes, one bought and one sold.</dd>\n    <dt>Width</dt><dd>The distance between the two strikes.</dd>\n    <dt>Debit / credit</dt><dd>Paid to open / received to open.</dd>\n    <dt>Leg</dt><dd>One option within a multi-option trade.</dd>\n  </dl>\n</article>']}, {'n': 9, 'title': 'Exercise, assignment and settlement', 'blurb': "What happens to an option still open at the end of its last day: SPY's shares vs. SPX's cash, automatic exercise, and pin risk after the bell.", 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 09</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Exercise</dt><dd>Using an option\'s right to buy or sell the shares.</dd>\n    <dt>Assignment</dt><dd>Being required to deliver on an option you wrote.</dd>\n    <dt>American / European</dt><dd>Exercisable any day / only at expiration.</dd>\n    <dt>Cash settlement</dt><dd>Paid in cash instead of shares.</dd>\n    <dt>Pin risk</dt><dd>Not knowing whether an option near its strike will be exercised.</dd>\n  </dl>\n</article>']}, {'n': 10, 'title': 'Reading a loser', 'blurb': 'How to tell what actually caused a losing trade: the stock went the other way, time ran out, the spread, or the timing of the entry.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 10</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Sample size</dt><dd>How many results you\'re judging from. Small samples mislead.</dd>\n  </dl>\n</article>']}, {'n': 11, 'title': 'Sizing and losing streaks', 'blurb': 'Why the amount risked per trade matters more than any single result: how long losing streaks get, and how losses compound.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 11</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Position size</dt><dd>How much of the account a trade puts at risk.</dd>\n    <dt>Losing streak</dt><dd>Losers in a row.</dd>\n    <dt>Drawdown</dt><dd>A fall from the account\'s high point.</dd>\n  </dl>\n</article>']}, {'n': 12, 'title': 'Keeping a journal', 'blurb': 'Turning a pile of trades into something you can learn from: what to record, writing the plan first, and tagging causes.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 12</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Journal</dt><dd>A record of each trade, the plan before it and what happened.</dd>\n    <dt>Cause tag</dt><dd>A label for the main reason a trade lost.</dd>\n  </dl>\n</article>']}, {'n': 13, 'title': 'Key intraday levels', 'blurb': 'VWAP, prior-day and premarket highs and lows, what “held” and “poked” mean, open interest, and breadth.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 13</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>VWAP</dt><dd>Volume-weighted average price of the session so far.</dd>\n    <dt>Prior close</dt><dd>Yesterday\'s last regular-session price.</dd>\n    <dt>Gap</dt><dd>Opening above or below the prior close.</dd>\n    <dt>Premarket high / low</dt><dd>The extremes of trading before the 8:30 CT open.</dd>\n    <dt>Open interest</dt><dd>Contracts at a strike still open, counted once a day.</dd>\n    <dt>Breadth</dt><dd>How many names share a move.</dd>\n  </dl>\n</article>']}, {'n': 14, 'title': 'Dealer hedging and gamma', 'blurb': 'What market makers do with the options they sell, why their hedging can push or calm a move, and the limits of “gamma exposure” numbers.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 14</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Market maker</dt><dd>A firm that quotes bids and asks and fills orders.</dd>\n    <dt>Hedge</dt><dd>A position held to offset another position\'s risk.</dd>\n    <dt>Gamma exposure (GEX)</dt><dd>An estimate of how much dealer hedges change as price moves.</dd>\n  </dl>\n</article>']}, {'n': 15, 'title': 'Who wins and who loses', 'blurb': 'The honest odds: why option buyers tend to overpay, how costs weigh on short-lived contracts, what research on retail 0DTE trading found, and what 0DTE does offer.', 'pages': ['<article class="page">\n  <p class="kicker">Glossary · Issue 15</p>\n  <h2>Terms from this issue</h2>\n  <dl class="glossary">\n    <dt>Zero-sum</dt><dd>One side\'s gain equals the other side\'s loss, before costs.</dd>\n    <dt>Volatility risk premium</dt><dd>The tendency for implied volatility to exceed the volatility that actually follows.</dd>\n  </dl>\n</article>']}]
try:
    sys.path.insert(0, str(ROOT / "private"))
    from early_chapters import ISSUES as _LATE
except ImportError:
    _LATE = LOCKED_STUBS
ISSUES += [dict(it) for it in _LATE]

ISSUES.sort(key=lambda it: it["n"])
assert [it["n"] for it in ISSUES] == list(range(1, len(ISSUES) + 1))


# --------------------------------------------------------------------------
NAV = """<nav class="bar">
  <button id="prev" type="button" aria-label="Previous page">&larr;</button>
  <div class="dots" id="dots"></div>
  <span class="pg" id="pg">1 / {n}</span>
  <button id="next" type="button" aria-label="Next page">&rarr;</button>
</nav>
</div>
<script>
const pages=[...document.querySelectorAll("article.page")];
const dots=document.getElementById("dots"),pg=document.getElementById("pg"),prev=document.getElementById("prev"),next=document.getElementById("next");
let i=0; pages.forEach(()=>dots.appendChild(document.createElement("i")));
function show(n){{i=Math.max(0,Math.min(pages.length-1,n));pages.forEach((p,k)=>p.classList.toggle("on",k===i));[...dots.children].forEach((d,k)=>d.classList.toggle("on",k===i));pg.textContent=(i+1)+" / "+pages.length;prev.disabled=i===0;next.disabled=i===pages.length-1;window.scrollTo(0,0);}}
prev.onclick=()=>show(i-1);next.onclick=()=>show(i+1);
document.addEventListener("keydown",e=>{{if(e.key==="ArrowRight"){{e.preventDefault();show(i+1)}}if(e.key==="ArrowLeft")show(i-1)}});
let x0=null,y0=null;const st=document.querySelector(".stage");
st.addEventListener("touchstart",e=>{{if(e.target.closest("svg"))return;x0=e.changedTouches[0].screenX;y0=e.changedTouches[0].screenY}},{{passive:true}});
st.addEventListener("touchend",e=>{{if(x0==null)return;const dx=e.changedTouches[0].screenX-x0,dy=e.changedTouches[0].screenY-y0;if(Math.abs(dx)>Math.abs(dy)){{if(dx<-40)show(i+1);if(dx>40)show(i-1)}}x0=null}});
show(0);
</script>
<script src="tape-notes-charts.js"></script>
</body>
</html>
"""


def head(title):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="tape-notes.css" />
  <link rel="stylesheet" href="tape-notes-charts.css" />
</head>
"""


def build_issue(it):
    n = it["n"]
    pages = it["pages"]
    body = (f'<body>\n<div class="wrap">\n<header class="top"><a href="book.html#contents" style="color:inherit;text-decoration:none">'
            f'Dumb Traders Exist</a><span>Chapter {n} of {len(ISSUES)} · Free</span></header>\n<div class="stage">\n\n')
    nxt = next((x for x in ISSUES if x["n"] == n + 1), None)
    link = (f'  <a class="next" href="tape-notes-{n + 1:02d}.html">Next: Chapter {n + 1} · {html.escape(nxt["title"])} →</a>\n' if nxt
            else '  <a class="next" href="book.html#contents">All chapters →</a>\n')
    last = max((k for k, pg in enumerate(pages) if 'class="glossary"' not in pg), default=len(pages) - 1)
    pages = [pg[:pg.rindex("</article>")] + link + "</article>" if k == last else pg for k, pg in enumerate(pages)]
    pages = [re.sub(r"Issue (\d\d)", lambda m: f"Chapter {int(m.group(1))}", pg).replace("this issue", "this chapter")
             .replace("This issue", "This chapter").replace("first issue", "first chapter") for pg in pages]
    for k, pg in enumerate(pages):
        body += (pg.replace('<article class="page">', '<article class="page on">', 1) if k == 0 else pg) + "\n\n"
    body += "</div>\n"
    return head(f"Chapter {n} · {it['title']} · Dumb Traders Exist") + body + NAV.format(n=len(pages))


INDEX = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Tape Notes</title>
  <link rel="stylesheet" href="tape-notes.css" />
  <style>
    .intro{{padding:6px 18px 4px}} .intro h1{{margin-bottom:8px}}
    .list{{padding:8px 16px;display:flex;flex-direction:column;gap:10px}}
    a.issue{{display:block;text-decoration:none;color:inherit;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:13px 15px}}
    a.issue:hover{{border-color:var(--gold)}}
    .issue-head{{display:flex;justify-content:space-between;font-family:ui-sans-serif,system-ui,sans-serif;font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin-bottom:5px}}
    .issue-head .start{{color:var(--gold)}}
    .issue-title{{font-size:18px;margin-bottom:4px}}
    .issue-body{{font-family:ui-sans-serif,system-ui,sans-serif;font-size:12.5px;line-height:1.45;color:var(--muted)}}
    .footer{{padding:14px 18px 28px;font-family:ui-sans-serif,system-ui,sans-serif;font-size:12px;line-height:1.5;color:var(--dim)}}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="top"><a href="index.html" style="color:inherit;text-decoration:none">The Options Desk</a><span>Tape Notes</span></header>
    <div class="intro">
      <p class="kicker">Learn</p>
      <h1>Options and 0DTE, from the ground up.</h1>
      <p>Education only, in reading order. Start with Issue 01 if you've never traded an option. Every issue has charts; no setups, signals or trade ideas.</p>
    </div>
    <div class="list">
{items}
    </div>
    <div class="footer">Free. A new issue every month; next up: {next_up}. Not advice.</div>
  </div>
</body>
</html>
"""

REDIRECT = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8" /><meta http-equiv="refresh" content="0; url=book.html#contents" />
<title>Tape Notes</title><link rel="canonical" href="book.html" /></head>
<body style="background:#0c1014;color:#e8edf2;font-family:system-ui,sans-serif;padding:24px">
Tape Notes is now a book (Part 1 free): <a href="book.html#contents" style="color:#c9b37a">0DTE: Dumb Traders Exist</a>.</body></html>
"""

NEXT_UP = "Issue 08, reading an options chain"


def main():
    items = []
    for it in ISSUES:
        n = it["n"]
        (ROOT / f"tape-notes-{n:02d}.html").write_text(build_issue(it))
        start = '<span class="start">Start here</span>' if n == 1 else f'<span>{len(it["pages"])} pages</span>'
        items.append(f'      <a class="issue" href="tape-notes-{n:02d}.html">\n'
                     f'        <div class="issue-head"><span>Issue {n:02d}</span>{start}</div>\n'
                     f'        <div class="issue-title">{html.escape(it["title"])}</div>\n'
                     f'        <div class="issue-body">{html.escape(it["blurb"], quote=False)}</div>\n      </a>')
    # 12/7: the issues became the book (scripts/build_book.py -> book.html);
    # both old hub URLs forward to its contents page.
    (ROOT / "tape-notes-index.html").write_text(REDIRECT)
    (ROOT / "tape-notes.html").write_text(REDIRECT)
    print(f"[build_tape_notes] wrote {len(ISSUES)} chapter pages and the hub redirects")


if __name__ == "__main__":
    main()
