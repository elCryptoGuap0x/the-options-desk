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
     f"<b>The day-trading rule.</b> In a US margin account, four or more day trades in five business days usually makes you a {T('pattern day trader')}, which requires $25,000 in the account. A same-day option bought and sold the same day is a day trade. (FINRA has proposed changing this rule; check your broker's current terms.)",
     "<b>Cash accounts</b> aren't subject to that rule, but you can only trade with settled cash; option trades settle the next business day."),
  P("Issue 02 is where the 0DTE part starts: what changes when the expiration is today."),
  '  <a class="next" href="tape-notes-02.html">Next: Issue 02 · The 0DTE clock →</a>'),
 glossary(1, [("Strike", "The price the option lets you buy at (call) or sell at (put)."), ("Expiration", "The date the option stops existing."),
  ("Call / put", "The right to buy / to sell 100 shares at the strike."), ("Underlying", "The stock or fund the option is about."),
  ("Premium", "The option's price, per share. ×100 for one contract."), ("In / at / out of the money", "Whether the option would be worth anything if it expired right now."),
  ("Writing", "Selling an option you don't own (sell to open)."), ("Trading levels", "Your broker's permission tiers for options."),
  ("Pattern day trader", "US margin-account status after 4+ day trades in 5 business days; needs $25,000.")]),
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
  UL("<b>Out of the money:</b> expires worthless. The buyer loses the whole premium.", "<b>In the money:</b> worth its intrinsic value, and can be exercised into shares (Issue 01, page 06).",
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

# ---------------------------------------------------------------- 04
ISSUES.append(dict(n=4, title="Two clocks", blurb="Why the stock can move the way you expected and the option can still lose: size, speed and path, with a worked example.",
pages=[
 page("Tape Notes · 04", "Two clocks",
  P("The stock runs on one clock: price. The option runs on two: price and time. They usually agree. This issue is about when they don't."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · The worked example", "Right direction, losing contract", C("twoclocks"),
  P("SPY rose all session with no pullback. The call still lost more than half its value, because the move was too small to reach the strike and too slow to beat the time decay.")),
 page("02 · Three things between the clocks", "Size, speed and path",
  UL("<b>Size:</b> the move has to be big enough to get past the strike and the spread.",
     "<b>Speed:</b> it has to happen before time decay eats the extrinsic value.",
     "<b>Path:</b> a move that dips first can push an option's price down a lot before the stock recovers."),
  box("being right about direction is necessary, never sufficient.")),
 page("03 · Flat is not neutral", "Time costs money every minute",
  P("If the stock goes nowhere, a same-day option buyer loses value anyway: Issue 02's decay chart shows an at-the-money call losing most of its value by 2:00 with the stock pinned in place.",
    "For the writer on the other side of that contract, the same flat afternoon is a gain.")),
 page("04 · Small move, big swing", "Option prices move more than the stock",
  P(f"Because of gamma (Issue 02), a 0.2% wiggle in SPY can move a same-day option 20% or more. That swing isn't always a change in the bigger picture; it can just be {T('quote noise')} on a contract with little time left."),
  '  <a class="next" href="tape-notes-05.html">Next: Issue 05 · Reading a loser →</a>'),
 glossary(4, [("Quote noise", "An option's price moving a lot while the stock barely moves."), ("Time decay", "See theta, Issue 02.")]),
]))

# ---------------------------------------------------------------- 05
ISSUES.append(dict(n=5, title="Reading a loser", blurb="How to tell what actually caused a losing trade: the stock went the other way, time ran out, the spread, or the timing of the entry.",
pages=[
 page("Tape Notes · 05", "Reading a loser",
  P("Most same-day option trades lose. Looking back at one is more useful when you can name what caused it than when you just call it bad luck."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · Four common causes", "What usually sinks a same-day option",
  LV(("<b>Wrong direction</b>", "the stock went the other way"), ("<b>Two clocks</b>", "the stock went your way, too little or too slowly (Issue 04)"),
     ("<b>The spread</b>", "the round-trip cost was most of the move (Issue 03)"), ("<b>Late</b>", "the move had mostly happened before the order filled")),
  P("Often more than one applies. Naming the main one is still more informative than “it lost.”")),
 page("02 · The first minutes", "What the start of a trade can show",
  P("A contract that never trades above its entry price at all often points to timing: the move was largely over when the order filled.",
    "A contract that goes up first and then falls back points somewhere else: the move happened but didn't last, or the contract wasn't sold while it was up.")),
 page("03 · Process vs. result", "A loss and a mistake are different things",
  P("A trade can follow a sensible plan and still lose: same-day options lose most of the time. A trade can also ignore every plan and win. Judging by the result alone rewards the second and punishes the first.",
    "Over many trades, the record of what was done shows more than any single result.")),
 page("04 · Small samples", "One trade proves very little",
  P(f"With few trades, one big winner or loser dominates the average. Results over a handful of trades say almost nothing about whether an approach works; the {T('sample size')} is too small.",
    "This site's own record is shown in percent for the same reason: it's a log, not proof of anything."),
  '  <a class="next" href="tape-notes-06.html">Next: Issue 06 · The levels on this site →</a>'),
 glossary(5, [("Sample size", "How many results you're judging from. Small samples mislead.")]),
]))

# ---------------------------------------------------------------- 06
ISSUES.append(dict(n=6, title="The levels on this site", blurb="VWAP, prior-day and premarket highs and lows, what “held” and “poked” mean in Desk notes, open interest, and breadth.",
pages=[
 page("Tape Notes · 06", "The levels on this site",
  P("The Desk tracker and Desk notes use a few standard reference prices that many intraday traders watch. This issue explains what each one is and how the site calculates it."),
  box("definitions, not signals. A level is where something happened before, not a promise about what happens next. Not advice.", "Job"), h1=True),
 page("01 · VWAP", "The day's average price, weighted by volume",
  P(f"{T('VWAP')} (volume-weighted average price) is the average price of the day's trading so far, with busier moments counting more. It restarts at the open and is recalculated every 5-minute bar from (high + low + close) ÷ 3 × volume.",
    "The tracker's ▲ / ■ / ▼ compares each ticker with its own VWAP; within 0.05% counts as “at.”"),
  C("spyday")),
 page("02 · Prior-day levels", "Yesterday's high, low and close",
  LV(("Prior-day high (PDH)", "yesterday's top"), ("Prior close (PDC)", "yesterday's last regular-session price"), ("Prior-day low (PDL)", "yesterday's bottom")),
  P(f"Today's % change is measured from the {T('prior close')}. Opening above or below it is a {T('gap')}.")),
 page("03 · Premarket levels", "The high and low before the open",
  P(f"SPY and QQQ trade before the 8:30 CT open, on thinner volume. The {T('premarket high')} (PMH) and {T('premarket low')} (PML) are the extremes of that early session.")),
 page("04 · Held vs. poked", "How Desk notes describe a level",
  UL("<b>Held:</b> three 5-minute closes in a row on the far side of a level.", "<b>Poked:</b> a close past the level, then a close back before three.",
     "<b>New high or low of the day:</b> a new extreme after the first 30 minutes, noted at most once an hour."),
  box("these describe what price did by a fixed rule. They aren't entries, exits or predictions.")),
 page("05 · Open interest", "How many contracts are still open",
  P(f"{T('Open interest')} (OI) is the number of contracts at a strike that exist and haven't been closed or expired. It's counted once a day, overnight. It isn't today's volume, and it doesn't say who is long or short."),
  C("oi")),
 page("06 · Breadth", "The nine leaders",
  P(f"A few very large companies carry much of SPY's and QQQ's weight. The hourly “Leaders: N of 9 above their VWAP” note is a quick read on {T('breadth')}: whether a move is broad or carried by a few names."),
  '  <a class="next" href="tape-notes-07.html">Next: Issue 07 · Who wins and who loses →</a>'),
 glossary(6, [("VWAP", "Volume-weighted average price of the session so far."), ("Prior close", "Yesterday's last regular-session price."),
  ("Gap", "Opening above or below the prior close."), ("Premarket high / low", "The extremes of trading before the 8:30 CT open."),
  ("Open interest", "Contracts at a strike still open, counted once a day."), ("Breadth", "How many names share a move.")]),
]))

# ---------------------------------------------------------------- 07
ISSUES.append(dict(n=7, title="Who wins and who loses", blurb="The honest odds: why option buyers tend to overpay, how costs weigh on short-lived contracts, what research on retail 0DTE trading found, and what 0DTE does offer.",
pages=[
 page("Tape Notes · 07", "Who wins and who loses",
  P("Every option trade has two sides. This issue looks at the odds on each side of a same-day option, with the evidence, so you can judge the game before you play it."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · Two sides", "One side's gain is the other's loss",
  P("Before costs, an option trade is zero-sum: what the buyer makes, the writer loses, and the reverse. After costs (spreads and fees) the two sides together lose money, and that money goes to market makers and brokers.",
    "So the question isn't whether 0DTE can pay: some trades pay a lot. It's which side tends to come out ahead over many trades.")),
 page("02 · Buyers tend to overpay", "The volatility risk premium",
  P(f"Implied volatility, the move priced into options, has historically tended to be larger than the move that actually happened. That gap is called the {T('volatility risk premium')}: on average, buyers pay a little more for options than they turn out to be worth, and writers collect it for taking on the risk."),
  C("vrp"),
  box("this is an average over many trades. Any single trade can go either way, and writers occasionally take very large losses.")),
 page("03 · Costs weigh most on cheap contracts", "The same spread, a bigger share",
  C("spreadshare"),
  P("A spread of a couple of cents is tiny on a $2 contract and enormous on a $0.04 one. The cheapest same-day contracts carry the heaviest costs relative to their price.")),
 page("04 · What research found", "Retail traders and 0DTE",
  P("Academic studies of retail 0DTE trading have found that retail traders as a group lose money on these contracts, with much of the loss coming from trading costs such as spreads rather than from picking the wrong direction.",
    "Results like these describe groups of traders, not any one person, but they're the best evidence available on how the game goes on average."),
  '  <p class="src">For example: Beckmeyer, Branger &amp; Gayda, “Retail Traders Love 0DTE Options… But Should They?” (2023 working paper).</p>'),
 page("05 · What 0DTE does offer", "Why people trade it anyway",
  UL("<b>Defined risk when buying:</b> the most you can lose is known before you start.", "<b>Small amounts:</b> a contract can cost a few dollars.",
     "<b>Nothing overnight:</b> positions are closed or expired by the end of the day.", "<b>Fast feedback:</b> every idea is resolved within hours, which makes it a quick way to learn how options behave."),
  P("Those are real features. None of them changes the average odds in pages 02–04.")),
 page("06 · Reading this site with that in mind", "What the trade log is, and isn't",
  P("The trades on this site are real and shown as percent of premium. They're a public log of one account, not a track record that proves anything, and not something to copy. Issue 05 explains why a handful of trades can't settle whether an approach works.",
    "Back to the start: Issue 01, What you bought."),
  '  <a class="next" href="tape-notes-index.html">All issues →</a>'),
 glossary(7, [("Zero-sum", "One side's gain equals the other side's loss, before costs."),
  ("Volatility risk premium", "The tendency for implied volatility to exceed the volatility that actually follows.")]),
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

# ---------------------------------------------------------------- 06 (new)
ISSUES.append(dict(n=6, title="The expected move", blurb="The forecast hidden in option prices: the straddle, how often the market beats it, VIX and VIX1D, and implied vs. realized volatility.",
pages=[
 page("Tape Notes · 06", "The expected move",
  P("Option prices contain a forecast: how far the market thinks the stock will move before expiration. You can read that forecast straight off the chain."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · The straddle", "One call plus one put, same strike",
  P(f"Owning both the at-the-money call and the at-the-money put is a {T('straddle')}. One of the two will finish with some value whichever way the stock goes, so the straddle's price is roughly the market's estimate of the size of the move, in either direction: the {T('expected move')}."),
  C("em")),
 page("02 · How often it's beaten", "About 4 days in 10, in the model",
  P("Under the standard model, the straddle's price is about 0.8 of a typical (one standard deviation) move. That means the stock finishes beyond the straddle's breakevens roughly 42% of the time, and inside them roughly 58%.",
    "Real markets have more quiet days and more wild days than the model, so actual frequencies differ, but the idea holds: the expected move is a middle estimate, not a limit.")),
 page("03 · VIX and VIX1D", "Volatility as an index", C("vix"),
  P(f"The {T('VIX')} is Cboe's index of the implied volatility of S&P 500 options over the next 30 days, as an annual percent. Dividing by about 16 (the square root of 252 trading days) turns it into a rough one-day move. {T('VIX1D')} does the same for just the next trading day, which is closer to what same-day options are pricing.")),
 page("04 · Implied vs. realized", "The forecast and what happened",
  P(f"{T('Realized volatility')} is how much the stock actually moved. When realized comes in below implied, option buyers lose on average and writers gain; when it comes in above, the reverse.",
    "Which one has usually been bigger is the subject of Chapter 15.")),
 page("05 · The move already spent", "Less time, smaller expected move",
  P("By midday part of the day's range has already happened. The straddle then prices only the move from now to the close, and that shrinks with the square root of the time left: with half the session left, the expected move is about 70% of the full-day figure, not 50%."),
  box("a big morning doesn't make the afternoon's expected move bigger by itself; implied volatility would have to rise for that.")),
 glossary(6, [("Straddle", "An at-the-money call and put on the same strike and expiration."), ("Expected move", "The size of move the straddle's price implies."),
  ("VIX", "Cboe's 30-day implied volatility index for the S&P 500."), ("VIX1D", "Cboe's one-day version of the VIX."),
  ("Realized volatility", "How much the price actually moved.")]),
]))

# ---------------------------------------------------------------- 07 (new)
ISSUES.append(dict(n=7, title="Event days", blurb="CPI, jobs and the Fed: why scheduled news raises same-day premium, and what happens to it the moment the news is out.",
pages=[
 page("Tape Notes · 07", "Event days",
  P("A few scheduled releases can move the whole market within a minute. Option prices know the calendar, and same-day options feel it most."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · The big three", "Scheduled releases (times in CT)",
  LV(("<b>CPI</b> (inflation)", "7:30, monthly, before the open"), ("<b>Jobs report</b>", "7:30, usually the first Friday"), (f"<b>{T('FOMC')}</b> (Fed rate decision)", "1:00, then a press conference at 1:30, eight times a year")),
  P("The site's Calendar card lists the next ones. Earnings from the very largest companies can move QQQ in a similar way, after the close.")),
 page("02 · Before and after", "Premium builds in, then drops out", C("event"),
  P(f"On a Fed day, the decision lands during the session. Until 1:00 CT, same-day options carry the extra uncertainty; at 1:00 it's resolved and that part of the price disappears at once, whichever way the market moves. That sudden drop is {T('IV crush')}.")),
 page("03 · Morning releases", "When the news comes before the open",
  P("CPI and the jobs report come out an hour before the 8:30 open, so the first reaction happens in premarket trading. By the open the surprise is mostly in the price already; same-day options are pricing the rest of the day, not the release itself.")),
 page("04 · Priced, not free", "Bigger moves, bigger prices",
  P("Event days often move more than ordinary days, but the options are priced for that. A large move on a Fed day can still leave a straddle buyer behind if the move was smaller than what was priced, and a quiet reaction can be a windfall for the writer."),
  box("the question is never only “will it move?” but “will it move more than it costs?”")),
 glossary(7, [("CPI", "Consumer Price Index, the monthly inflation report."), ("FOMC", "The Fed committee that sets interest rates."),
  ("IV crush", "The fall in implied volatility once an awaited event is over.")]),
]))

# ---------------------------------------------------------------- 08 (new)
ISSUES.append(dict(n=8, title="Spreads", blurb="Two options at once: how a vertical spread fixes both the most you can lose and the most you can make, and the writer's version.",
pages=[
 page("Tape Notes · 08", "Spreads",
  P(f"A {T('spread')} combines two or more options in one trade, one bought and one sold. It changes the shape of the outcome: the most it can lose and the most it can make are both fixed in advance."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · A call debit spread", "Buy one strike, sell a higher one", C("vertical"),
  P(f"Buy the 600 call and sell the 602 call, same expiration: a {T('vertical spread')}. The call sold pays for part of the call bought, so it costs less. At expiration the spread is worth between $0 and $2.00, the distance between the strikes (its {T('width')}), so the most it can make is the width minus what it cost.")),
 page("02 · The trade-offs", "What changes compared with one call",
  UL("<b>Cheaper:</b> the sold call offsets part of the cost.", "<b>Capped:</b> above the upper strike, gains stop.",
     "<b>Slower decay:</b> the sold call loses time value too, which partly offsets the bought call's decay.",
     "<b>Two spreads to cross:</b> each leg has its own bid and ask, going in and coming out (Chapter 3).")),
 page("03 · Credit spreads", "The writer's version, with a fence",
  P(f"Reverse it: sell the 600 call and buy the 602 call. You collect a {T('credit')} up front. The most you can lose is the width minus the credit, instead of the open-ended loss of a lone written call (Chapter 2).",
    "Brokers usually require a higher options approval level for spreads than for buying single options.")),
 page("04 · At the bell", "When the close lands between the strikes",
  P("If the stock finishes between the two strikes, one leg is in the money and the other isn't. For SPY options that can mean shares being bought or sold through exercise or assignment (Chapter 9). Many brokers close or handle such positions near expiration, and the rules vary by broker.")),
 glossary(8, [("Spread", "Two or more options traded together. (Not the same as the bid/ask spread.)"), ("Vertical spread", "Same expiration, different strikes, one bought and one sold."),
  ("Width", "The distance between the two strikes."), ("Debit / credit", "Paid to open / received to open."), ("Leg", "One option within a multi-option trade.")]),
]))

# ---------------------------------------------------------------- 09 (new)
ISSUES.append(dict(n=9, title="Exercise, assignment and settlement", blurb="What happens to an option still open at the end of its last day: SPY's shares vs. SPX's cash, automatic exercise, and pin risk after the bell.",
pages=[
 page("Tape Notes · 09", "Exercise, assignment and settlement",
  P("Most same-day options are closed before the bell. This chapter is about the ones that aren't: what an open option turns into at the end of its last day."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · Exercise and assignment", "Using the right, and being on the other side",
  P(f"To {T('exercise')} is to use the right: a call holder buys 100 shares at the strike; a put holder sells 100 shares at the strike. The writer on the other side is {T('assigned')} and has to deliver.",
    "At expiration, options in the money by $0.01 or more are exercised automatically by the clearinghouse (the OCC) unless the holder says otherwise.")),
 page("02 · SPY vs. SPX", "Same index, different contracts",
  LV(("<b>SPY, QQQ</b>", "ETF options: settle in shares"), ("", "American-style: can be exercised any day"), ("<b>SPX</b>", "index options: settle in cash"),
     ("", "European-style: only at expiration"), ("", "about 10× the size of SPY"), ("<b>XSP</b>", "a mini SPX, one-tenth the size")),
  P("In the US, index options like SPX are taxed differently from ETF options like SPY. A tax professional can explain how that applies to a particular situation.")),
 page("03 · What one contract turns into", "Shares or cash", C("settle"),
  P("A small option can turn into a very large stock position. One SPY call that finishes in the money becomes an order to buy 100 shares, which costs far more than the option did.")),
 page("04 · Pin risk", "When the close lands near a strike",
  P(f"SPY options stop trading at the 3:00 CT close, but holders can still choose to exercise until about 4:30 CT, and SPY keeps trading after hours. A writer whose short option closed just out of the money can still be assigned if the stock moves after the bell. That uncertainty is {T('pin risk')}.")),
 page("05 · Brokers step in", "Closing positions for you",
  P("If an account couldn't pay for the shares an exercise would create, many brokers close the position themselves near expiration, sometimes at a poor price. Each broker publishes its own expiration rules.")),
 glossary(9, [("Exercise", "Using an option's right to buy or sell the shares."), ("Assignment", "Being required to deliver on an option you wrote."),
  ("American / European", "Exercisable any day / only at expiration."), ("Cash settlement", "Paid in cash instead of shares."),
  ("Pin risk", "Not knowing whether an option near its strike will be exercised.")]),
]))

# ---------------------------------------------------------------- 11 (new)
ISSUES.append(dict(n=11, title="Sizing and losing streaks", blurb="Why the amount risked per trade matters more than any single result: how long losing streaks get, and how losses compound.",
pages=[
 page("Tape Notes · 11", "Sizing and losing streaks",
  P(f"Same-day options lose often. How much each loss takes out of the account, the {T('position size')}, decides whether an ordinary losing streak is a bad week or the end of the account."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · Streaks are normal", "Long runs of losers happen", C("streak"),
  P("Even if 4 trades in 10 win, a run of 5 losers in a row is close to certain somewhere in 100 trades, and a run of 8 happens about half the time. Streaks come from chance alone; they don't need anything to be wrong.")),
 page("02 · Losses compound", "Getting back to even is harder", C("recover"),
  P(f"A 50% {T('drawdown')} needs a 100% gain to recover. The deeper the loss, the faster the climb back steepens.")),
 page("03 · Same streak, different sizes", "Six losers in a row",
  P("Suppose every trade can lose its whole premium, and six in a row do. What's left depends only on the share of the account spent on each trade:"),
  LV(("2% per trade", "88.6% left"), ("10% per trade", "53.1% left"), ("25% per trade", "17.8% left")),
  P("The trades are identical in each row. Only the size changed.")),
 page("04 · Why this site shows percent", "Percent of premium, not of the account",
  P("A +34% trade on this site means the option's price rose 34% from entry to exit. It says nothing about how large the position was compared with the account, which the site deliberately doesn't publish.")),
 glossary(11, [("Position size", "How much of the account a trade puts at risk."), ("Losing streak", "Losers in a row."),
  ("Drawdown", "A fall from the account's high point.")]),
]))

# ---------------------------------------------------------------- 12 (new)
ISSUES.append(dict(n=12, title="Keeping a journal", blurb="Turning a pile of trades into something you can learn from: what to record, writing the plan first, and tagging causes.",
pages=[
 page("Tape Notes · 12", "Keeping a journal",
  P(f"A trade {T('journal')} turns a pile of fills into something you can learn from. It's the tool behind Chapter 10."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · One entry", "What a single record can hold",
  '  <span class="ex-tag">Example · invented</span>',
  MOCK(("Date, time", "Tue 10:05 CT"), ("Contract", "SPY 600 call, 0DTE"), ("Bid / ask at entry", "1.40 / 1.42"), ("Filled / exited", "1.42 / 1.10"),
       ("Result", "−22.5%"), ("Written before", "what I expected, and what would show it was wrong"), ("Main cause", "two clocks: right way, too slow")),
  P("Prices and times can come straight from the broker's history. The two text lines can only come from you.")),
 page("02 · Write it before", "The plan comes first",
  P("The most useful line is the one written before the order: what you expect and what would show you're wrong. Written afterwards, memory quietly edits it to fit the result.")),
 page("03 · Tag the cause", "What costs the most", C("journal"),
  P(f"Each losing trade gets one {T('cause tag')} from Chapter 10. After a few dozen trades the tallies show which kind of loss happens most and which costs the most, which are often different.")),
 page("04 · Reading it honestly", "Process alongside result",
  P("Count how often the written plan was followed, not only how often it won. A plan followed and lost is a different entry from a plan ignored and won (Chapter 10, process vs. result).")),
 glossary(12, [("Journal", "A record of each trade, the plan before it and what happened."), ("Cause tag", "A label for the main reason a trade lost.")]),
]))

# ---------------------------------------------------------------- 14 (new)
ISSUES.append(dict(n=14, title="Dealer hedging and gamma", blurb="What market makers do with the options they sell, why their hedging can push or calm a move, and the limits of “gamma exposure” numbers.",
pages=[
 page("Tape Notes · 14", "Dealer hedging and gamma",
  P("You'll hear that “dealer gamma” moves the market. This chapter explains the idea, and why the numbers quoted for it are estimates."),
  box(NOT_ADVICE, "Job"), h1=True),
 page("01 · The other side", "Market makers",
  P(f"Most option trades are filled by {T('market makers')}, often called dealers. They earn the bid/ask spread and don't want a bet on direction, so they {T('hedge')}: a dealer short one call with a delta of 0.50 holds about 50 shares against it.")),
 page("02 · Hedges change with price", "Pushing or leaning", C("hedge"),
  P("Delta changes as the stock moves (gamma, Chapter 2), so the hedge has to be adjusted. A dealer who is short options buys as the price rises and sells as it falls, which adds to the move. A dealer who is long options does the opposite, which leans against it.")),
 page("03 · “Gamma exposure”", "Estimates built on a guess",
  P(f"Some sites publish {T('gamma exposure')} (GEX) figures by adding up gamma across strikes using open interest. But open interest doesn't say who is long and who is short (Chapter 13), so these figures have to assume it. Different assumptions give different answers.")),
 page("04 · The limits", "One flow among many",
  UL("Dealers also hedge with futures and other options, not just shares.", "Hedging is one source of buying and selling among many.",
     "Much same-day volume is opened and closed by the same traders within hours.", "Studies disagree about how much these flows move the index."),
  box("a useful idea for understanding how prices can behave, not a map of where they'll go.")),
 glossary(14, [("Market maker", "A firm that quotes bids and asks and fills orders."), ("Hedge", "A position held to offset another position's risk."),
  ("Gamma exposure (GEX)", "An estimate of how much dealer hedges change as price moves.")]),
]))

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
    last = max(k for k, pg in enumerate(pages) if 'class="glossary"' not in pg)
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
Tape Notes is now a free book: <a href="book.html#contents" style="color:#c9b37a">0DTE: Dumb Traders Exist</a>.</body></html>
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
