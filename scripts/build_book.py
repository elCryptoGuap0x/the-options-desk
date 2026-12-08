#!/usr/bin/env python3
"""
build_book.py -- assembles the Tape Notes into one book: "0DTE: Dumb Traders Exist".

Added 12/7 (user: "make it like a book ... totally free",
title "Dumb Traders Exist"). Reads the finished chapter pages
tape-notes-01.html ... (text from build_tape_notes.py, charts from
tape_notes_charts.py) and writes:

    book-full.html  the full edition (all chapters + glossary), the one sold
                    on Amazon. GIT-IGNORED: never commit it, this repo is public.
    book.html       the free edition on the site (12/7, user: "part 1 for free
                    including the glossary, then a link to the full book"):
                    front matter, contents, Part 1, one locked page per later
                    part (chapter titles and blurbs, Amazon link), the glossary
                    of every term in the book, the end. Remembers the page.
    tape-notes-NN.html for every chapter after Part 1: replaced by a redirect
                    to its locked page, so the site no longer serves them.
    book.pdf / book-full.pdf are printed by scripts/build_book_pdf.js

AMAZON_URL below is the "full book" link; empty shows "coming soon".
Because the chapter pages after Part 1 are stubbed at the end of a run,
rerun build_tape_notes.py and the charts script before building again.

Chapter text is never edited here -- only "Issue 0N" -> "Chapter N" wording
and the per-issue "next issue" links (the page turn does that in a book).

Full rebuild, in order:
    python3 scripts/build_tape_notes.py
    python3 scripts/tape_notes_charts.py --state DIR
    python3 scripts/build_book.py
    node scripts/build_book_pdf.js
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_tape_notes import ISSUES  # noqa: E402
sys.path.insert(0, str(ROOT / "private"))

TITLE = "0DTE: Dumb Traders Exist"
SUB = "Same-day options, explained for the rest of us"
EDITION = "First edition · December 2026"
# Full-edition-only extras (50 scenarios, formula sheet) live in private/, which
# is git-ignored and never committed. Without it the full edition is built
# without them.
try:
    from scenarios import SCENARIOS, FORMULAS  # noqa: E402
except ImportError:
    SCENARIOS, FORMULAS = [], []
AMAZON_URL = ""  # the full book's Amazon page; empty = "coming soon"
FREE_CHAPTERS = {1, 2, 3, 4}  # Part 1
LOCK = ('<svg class="lk-ic" viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="7" width="10" height="7" rx="1.5"/>'
        '<path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" fill="none"/></svg>')
PARTS = [("Part 1 · The basics", [1, 2, 3, 4]), ("Part 2 · Price and time", [5, 6, 7]),
         ("Part 3 · Structures and the bell", [8, 9]), ("Part 4 · Your own trades", [10, 11, 12]),
         ("Part 5 · The market and the odds", [13, 14, 15])]

# Full-edition-only chapters (private/chapters.py, git-ignored): new parts
# after Part 5. Without the file the book is the 15 public chapters.
try:
    from chapters import CH as EXTRA_CH, EXTRA_PARTS  # noqa: E402  (private/ is on sys.path)
    for _c in EXTRA_CH:
        _c["private"] = True
except ImportError:
    EXTRA_CH, EXTRA_PARTS = [], []
BOOK_CH = ISSUES + EXTRA_CH
BOOK_PARTS = PARTS + EXTRA_PARTS
TOC_MAX = 17  # rows per contents page (the free edition's single page has 17)
NUM_WORDS = {15: "fifteen", 27: "twenty-seven", 28: "twenty-eight", 29: "twenty-nine"}

ART = re.compile(r'<article class="page(?: on)?">.*?</article>', re.S)


def chapter_pages(it):
    n = it["n"]
    src = ("\n".join(it["pages"]) if it.get("private")
           else (ROOT / f"tape-notes-{n:02d}.html").read_text())
    pages = ART.findall(src)
    if not pages:
        sys.exit(f"[build_book] tape-notes-{n:02d}.html is a redirect stub; rerun "
                 "build_tape_notes.py and tape_notes_charts.py first")
    out = []
    for p in pages:
        p = p.replace('<article class="page on">', '<article class="page">')
        p = re.sub(r'\s*<a class="next"[^>]*>.*?</a>', "", p, flags=re.S)
        p = re.sub(r'kicker">Tape Notes · (\d\d)', lambda m: f'kicker">Chapter {int(m.group(1))} · Start', p)
        p = re.sub(r"Issue (\d\d)", lambda m: f"Chapter {int(m.group(1))}", p)
        p = re.sub(r"\b([Tt])his issue\b", r"\1his chapter", p)
        p = p.replace("first issue", "first chapter").replace("Terms from this issue", "Terms from this chapter")
        p = p.replace('<article class="page">', f'<article class="page" data-ch="{n}">', 1)
        # 12/8 (peer review): one disclaimer up front and one at the end, not one per chapter
        p = re.sub(r'\s*<div class="box"><b>Job:</b> Education only: how the instrument works, not what to trade\. Not advice\.</div>', "", p)
        p = p.replace(" Not advice.</div>", "</div>")
        out.append(p)
    opener = (f'<article class="page opener" data-ch="{n}" id="ch{n}">\n'
              f'  <p class="kicker">Chapter {n}</p>\n  <div class="ch-num">{n:02d}</div>\n'
              f'  <h1>{html.escape(it["title"])}</h1>\n  <p class="ch-blurb">{html.escape(it["blurb"], quote=False)}</p>\n</article>')
    return [opener] + out


def front(full):
    cover = """<article class="page cover" data-ch="0">
  <img class="cover-img" src="book/cover.jpg" alt="Cover: 0DTE: Dumb Traders Exist. Same-day options, explained for the rest of us. The Options Desk, first edition." />
</article>"""
    title = f"""<article class="page titlepage" data-ch="0">
  <div class="tp-big">0DTE</div>
  <div class="tp-acr"><span><b>D</b>umb</span> <span><b>T</b>raders</span> <span><b>E</b>xist</span></div>
  <p class="tp-sub">{SUB}</p>
  <div class="tp-rule"></div>
  <p class="tp-by">The Options Desk</p>
  <p class="fine">{EDITION}</p>
</article>"""
    rights = f"""<article class="page copyright" data-ch="0">
  <p class="kicker">Copyright and disclosures</p>
  <p><b>0DTE: Dumb Traders Exist</b><br>Same-day options, explained for the rest of us</p>
  <p>© 2026 The Options Desk. {EDITION}.<br>{RIGHTS_FULL if full else RIGHTS_FREE}</p>
  <h3>Written with AI</h3>
  <p>This book was written with the help of AI: Claude, an AI model made by Anthropic, drafted the text and charts at the direction of The Options Desk, which is responsible for them. The experience behind it is real: several months of trading 0DTE options on SPY, QQQ and single stocks, with real wins and losses (see About the author). The examples are invented. AI can make mistakes; please tell us if you find one.</p>
  <h3>Not financial advice</h3>
  <p>This book is for education and entertainment only. It explains how options work; it does not recommend buying or selling any security or using any strategy, and it is not investment, tax or legal advice. The author is not a registered investment adviser or broker-dealer. Options involve substantial risk and are not suitable for every investor; same-day options can lose their entire value within minutes. Before trading options, read <i>Characteristics and Risks of Standardized Options</i>, the options disclosure document published by the Options Clearing Corporation.</p>
  <h3>About the charts and examples</h3>
  <p>Charts marked “Model” are calculated illustrations, not market data or forecasts. Prices, trades and journal entries marked “Example” are invented. Real-data charts carry their date; Chapter 28 pairs real stock prices with model option prices. Past performance does not guarantee future results.</p>
  <h3>Trademarks</h3>
  <p>SPY, QQQ, SPX, XSP, VIX and VIX1D are trademarks of their respective owners. This book is not affiliated with or endorsed by them, by any exchange or by any broker.</p>
</article>"""
    dedication = """<article class="page dedication" data-ch="0">
  <p>For everyone who bought the lottery ticket at 2:55.</p>
  <p class="fine">We've all been there.</p>
</article>"""
    foreword = f"""<article class="page" data-ch="0">
  <p class="kicker">Before you start</p>
  <h2>Who this is for</h2>
  <p>For anyone who has heard about 0DTE (options that expire the same day they're traded) and wants to understand what they are before putting a dollar in. No experience needed: Chapter 1 starts from "what is an option."</p>
  <p>The title is a joke on us. Most people learn 0DTE by losing money first. This book is the explanation we wish we'd read before that.</p>
  <p>It explains how the instrument works: prices, time, costs, odds. It never says what to trade or when; there are no setups or signals in here.{" Chapter 28 shows a process for planning, sizing and exiting whatever you decide." if EXTRA_CH else ""}</p>
{"" if full else FREE_BOX}
</article>"""
    by_n = {it["n"]: it for it in BOOK_CH}
    toc_rows = []
    for part, ns in BOOK_PARTS:
        toc_rows.append(f'    <div class="part">{html.escape(part)}</div>')
        for n in ns:
            if full or n in FREE_CHAPTERS:
                toc_rows.append(f'    <a href="#ch{n}" data-go="ch{n}"><span>{n:02d}</span><b>{html.escape(by_n[n]["title"])}</b></a>')
            else:
                lid = locked_id(n)
                toc_rows.append(f'    <a class="locked" href="#{lid}" data-go="{lid}"><span>{n:02d}</span><b>{html.escape(by_n[n]["title"])}</b>{LOCK}</a>')
        if full and SCENARIOS:
            k = [p for p, _ in BOOK_PARTS].index(part) + 1
            toc_rows.append(f'    <a href="#check-p{k}" data-go="check-p{k}"><span>✓</span><b>Check yourself</b></a>')
    after = ('    <div class="part">After</div>\n' + (AFTER_EXTRA if (full and SCENARIOS) else "")
             + '    <a href="#glossary" data-go="glossary"><span>··</span><b>Glossary</b></a>\n'
             + f'    <a href="#end" data-go="end"><span>··</span><b>{"The end" if full else "The end and the PDF"}</b></a>')
    # The full edition's contents (with "Check yourself" rows) is too tall for
    # one page: split it before Part 4.
    starts = [i for i, r in enumerate(toc_rows) if 'class="part"' in r] + [len(toc_rows)]
    groups = [toc_rows[a:b] for a, b in zip(starts, starts[1:])]
    blocks, cur = [], []
    for g in groups:
        if cur and len(cur) + len(g) > TOC_MAX:
            blocks.append(cur)
            cur = []
        cur = cur + g
    blocks.append(cur)
    tocs = []
    for i, rows in enumerate(blocks):
        last = i == len(blocks) - 1
        tocs.append(f"""<article class="page" data-ch="0"{' id="contents"' if i == 0 else ""}>
  <p class="kicker">Contents{f" · {i + 1} of {len(blocks)}" if len(blocks) > 1 else ""}</p>
{f"  <h2>{len(BOOK_CH)} chapters</h2>" + chr(10) if i == 0 else ""}  <nav class="toc">
{chr(10).join(rows)}
{after if last else ""}
  </nav>
</article>""")
    return [cover, title, rights, dedication, foreword] + tocs


BLURB = [
    "Same-day options are the fastest-growing corner of the stock market, and most people learn them the expensive way.",
    "This book is the cheap way. In __N__ short chapters and more than twenty-five charts, it explains what you're actually buying, why an option can lose money even when you called the direction right, what the bid/ask spread quietly costs, how the expected move is priced, what happens at the 3:00 bell, how losing streaks and position size interact, and who tends to win and lose at 0DTE.",
    "No setups. No signals. No guru. Just how the thing works, in plain English, from a desk that trades it with real money and is honest enough to put “dumb traders” on the cover.",
]


def back_cover(full):
    blurb = [BLURB[0], BLURB[1].replace("__N__", NUM_WORDS.get(len(BOOK_CH), str(len(BOOK_CH))))] + (["Fifty scenarios with answers let you check yourself as you go, and a formula sheet keeps the math in one place."]
                         if SCENARIOS else []) + BLURB[2:]
    paras = "\n".join(f"  <p>{html.escape(t, quote=False)}</p>" for t in blurb)
    return f"""<article class="page backcover" data-ch="99" id="back">
  <p class="kicker">0DTE: Dumb Traders Exist</p>
  <h2>Here today, gone by 3:00.</h2>
{paras}
  <div class="bc-foot"><span>The Options Desk</span><span>Education · Personal finance</span></div>
  <p class="fine">Written with the help of AI, from real-world experience trading 0DTE. Not financial advice.{"" if full else " Part 1 free; the full book is on Amazon."}</p>
</article>"""


ABOUT = """<article class="page" data-ch="99" id="about">
  <p class="kicker">About the author</p>
  <h2>The Options Desk</h2>
  <p>The Options Desk is a pen name. The desk spent several months trading 0DTE options with real money: SPY, QQQ and single stocks such as NVDA and TSLA.</p>
  <p>There were real wins and real losses, and more losses than planned. So the desk stepped back to work out why: what the contracts actually cost, what the clock did to them, and which habits turned small mistakes into big ones. This book is what the desk wishes it had read first.</p>
  <p>The desk is not a registered investment adviser or broker-dealer, and it doesn't sell trade signals or alerts.</p>
  <p>This book was written with the help of AI: planned by the desk from its real-world experience and drafted with Claude, an AI model made by Anthropic. The charts were calculated, not drawn by hand, and the rules it describes were checked against current sources as of December 2026.</p>
</article>"""


def back(full):
    if full:
        return [ABOUT, """<article class="page" data-ch="99" id="end">
  <p class="kicker">The end (for now)</p>
  <h2>That's the book.</h2>
  <p>If you got this far, you know more about same-day options than most people trading them. That's the whole point.</p>
  <p class="fine">Entertainment and education only. Not financial advice. Nothing here is a recommendation to buy or sell anything. Options involve risk and aren't suitable for everyone.</p>
</article>"""]
    return [ABOUT, f"""<article class="page" data-ch="99" id="end">
  <p class="kicker">The end (for now)</p>
  <h2>That's Part 1.</h2>
  <p>You now know what you're buying, how the same-day clock works, what the fill costs and how to read a chain. Chapters 5 to {len(BOOK_CH)} (price and time, spreads, the bell, sizing, who wins and loses{", and much more" if EXTRA_CH else ""}) are in the full book.</p>
  {buy_button()}
  <a class="dl ghost" href="book.pdf" download>Download Part 1 as a PDF</a>
  <p class="fine">Part 1 is free to share with anyone who's about to learn 0DTE the expensive way.</p>
  <p class="fine">Entertainment and education only. Not financial advice. Nothing here is a recommendation to buy or sell anything. Options involve risk and aren't suitable for everyone.</p>
  <p class="fine"><a href="index.html">Back to The Options Desk</a></p>
</article>"""]


RIGHTS_FULL = "All rights reserved."
RIGHTS_FREE = ("Free sample: Part 1 (Chapters 1 to 4) and the glossary. Free to read and to share, "
               "unchanged, with credit. The full book is sold on Amazon.")
FREE_BOX = ('  <div class="box"><b>Free sample:</b> Part 1 (Chapters 1 to 4) and the glossary of every term in the book. '
            f'The full book, all {len(BOOK_CH)} chapters, is on Amazon.</div>')


AFTER_EXTRA = ('    <a href="#formulas" data-go="formulas"><span>··</span><b>Formula sheet</b></a>\n'
               '    <a href="#answers" data-go="answers"><span>··</span><b>Answers to the scenarios</b></a>\n')
EXTRAS_LINE = "The full book also has 50 scenarios with answers and reasoning, and a formula sheet."
E = lambda t: html.escape(t, quote=False)


def scenario_pages(k):
    """Part k's scenarios: an opener, then one page per scenario."""
    items = [(i + 1, sc) for i, sc in enumerate(SCENARIOS) if sc["part"] == k]
    if not items:
        return []
    part = BOOK_PARTS[k - 1][0]
    first, last = items[0][0], items[-1][0]
    out = [f"""<article class="page" data-ch="Q" id="check-p{k}">
  <p class="kicker">{E(part)} · Check yourself</p>
  <h2>Scenarios {first} to {last}</h2>
  <p>{len(items)} situations built from the chapters you just read. Each asks what happens, what something costs or what a number means. None of them is a trade to take.</p>
  <p>Pick an answer before you turn the page. The answers, with the reasoning and the chapter to reread, are at the back of the book.</p>
  <div class="box">The prices are invented, most of them from the book's own model.</div>
</article>"""]
    for num, sc in items:
        ch = "\n".join(f'    <li><b>{L}</b><span>{E(c)}</span></li>' for L, c in zip("ABCD", sc["choices"]))
        out.append(f"""<article class="page scen" data-ch="Q">
  <p class="kicker">Scenario {num} of {len(SCENARIOS)} · Chapter {sc["ch"]}</p>
  <h2>{E(sc["title"])}</h2>
  <p>{E(sc["setup"])}</p>
  <p class="sq">{E(sc["q"])}</p>
  <ol class="choices">
{ch}
  </ol>
  <p class="fine">Answer {num} is at the back of the book.</p>
</article>""")
    return out


def formula_pages():
    if not FORMULAS:
        return []
    groups = [FORMULAS[:1], FORMULAS[1:3], FORMULAS[3:]]
    out = []
    for i, grp in enumerate(groups):
        body = ""
        for sec, rows in grp:
            r = "\n".join(f'    <div class="fx"><span>{E(a)}</span><b>{E(b)}</b>{f"<i>{E(c)}</i>" if c else ""}</div>' for a, b, c in rows)
            body += f'  <h3 class="fx-h">{E(sec)}</h3>\n  <div class="fx-list">\n{r}\n  </div>\n'
        out.append(f"""<article class="page" data-ch="F"{' id="formulas"' if i == 0 else ""}>
  <p class="kicker">Formula sheet · {i + 1} of {len(groups)}</p>
{"  <h2>The math in one place</h2>" + chr(10) if i == 0 else ""}{body}</article>""")
    return out


ANS_PER_PAGE = 2


def answer_pages():
    if not SCENARIOS:
        return []
    nums = list(enumerate(SCENARIOS, 1))
    chunks = [nums[i:i + ANS_PER_PAGE] for i in range(0, len(nums), ANS_PER_PAGE)]
    out = []
    for i, chunk in enumerate(chunks):
        body = "\n".join(
            f'  <div class="ans"><p class="ans-h"><span>{n}</span>{E(sc["title"])} <b>{sc["ans"]}</b></p>'
            f'<p class="ans-c">{E(sc["choices"]["ABCD".index(sc["ans"])])}</p>'
            f'<p>{E(sc["why"])}</p><p class="ans-ref">Chapter {sc["ch"]}</p></div>' for n, sc in chunk)
        out.append(f"""<article class="page" data-ch="A"{' id="answers"' if i == 0 else ""}>
  <p class="kicker">Answers · {chunk[0][0]}{"–" + str(chunk[-1][0]) if len(chunk) > 1 else ""}</p>
{body}
</article>""")
    return out


# 12/8 (user): the full PDF + EPUB can be requested through the site's tip
# jar. Web only: hidden in print, so book.pdf has no tip mention (CLAUDE.md).
REQUEST = ('<a class="dl req web-only" href="index.html#tip">Get the full book now: '
           'request the PDF + EPUB through the tip jar</a>')


def buy_button():
    if AMAZON_URL:
        return (f'<a class="dl" href="{html.escape(AMAZON_URL)}" target="_blank" rel="noopener">Get the full book on Amazon</a>'
                f'\n  {REQUEST}')
    return f'<span class="dl soon print-only">Full book coming soon on Amazon</span>\n  {REQUEST}'


def lock_chunks(ns):
    """A part's chapters split so no locked page lists more than 4."""
    if len(ns) <= 4:
        return [ns]
    h = (len(ns) + 1) // 2
    return [ns[:h], ns[h:]]


def locked_id(n):
    k = next(i for i, (_, ns) in enumerate(BOOK_PARTS) if n in ns)
    j = next(j for j, c in enumerate(lock_chunks(BOOK_PARTS[k][1])) if n in c)
    return f"locked-p{k + 1}" + (f"-{j + 1}" if j else "")


def locked_pages():
    """One page per part after Part 1: its chapters' titles and blurbs, locked."""
    by_n = {it["n"]: it for it in BOOK_CH}
    out, first = [], True
    for k, (part, ns) in enumerate(BOOK_PARTS):
        if all(n in FREE_CHAPTERS for n in ns):
            continue
        intro = (f'  <p>That\'s the end of the free part. The rest of the book is in the full edition; '
                 f'the glossary at the back still covers every term in all {len(BOOK_CH)} chapters.</p>\n') if first else ""
        chunks = lock_chunks(ns)
        for j, cns in enumerate(chunks):
            rows = "\n".join(
                f'    <div class="lk"><span>{n:02d}</span><div><b>{html.escape(by_n[n]["title"])}</b>'
                f'<p>{html.escape(by_n[n]["blurb"], quote=False)}</p></div>{LOCK}</div>' for n in cns)
            more = f" · {j + 1} of {len(chunks)}" if len(chunks) > 1 else ""
            pid = f"locked-p{k + 1}" + (f"-{j + 1}" if j else "")
            out.append(f"""<article class="page locked-part" data-ch="L" id="{pid}">
  <p class="kicker">{html.escape(part)} · In the full book{more}</p>
  <h2>{"Part 1 ends here" if first else html.escape(part.split(" · ", 1)[1])}</h2>
{intro if first else ""}{f"  <p class='fine'>{EXTRAS_LINE}</p>{chr(10)}" if (first and SCENARIOS) else ""}  <div class="lk-list">
{rows}
  </div>
  {buy_button()}
</article>""")
            first = False
        first = False
    return out


GL_ROW = re.compile(r"<dt>(.*?)</dt><dd>(.*?)</dd>", re.S)
GL_PER_PAGE = 10


def glossary_pages():
    """Every chapter's glossary terms, merged, A-Z, with the chapters they come from."""
    terms = {}
    for it in BOOK_CH:
        src = ("\n".join(it["pages"]) if it.get("private")
               else (ROOT / f"tape-notes-{it['n']:02d}.html").read_text())
        for t, d in GL_ROW.findall(src):
            d = re.sub(r"Issue (\d\d)", lambda m: f"Chapter {int(m.group(1))}", d)
            key = re.sub(r"<[^>]+>", "", t).lower()
            if key in terms:
                terms[key][2].append(it["n"])
            else:
                terms[key] = [t, d, [it["n"]]]
    rows = [terms[k] for k in sorted(terms)]
    chunks = [rows[i:i + GL_PER_PAGE] for i in range(0, len(rows), GL_PER_PAGE)]
    out = []
    for i, chunk in enumerate(chunks):
        dl = "\n".join(f'    <dt>{t} <span class="gl-ch">Ch {", ".join(str(n) for n in sorted(set(ns)))}</span></dt><dd>{d}</dd>'
                       for t, d, ns in chunk)
        head = ('  <h2>Every term in the book</h2>\n' if i == 0 else "")
        out.append(f"""<article class="page" data-ch="G"{' id="glossary"' if i == 0 else ""}>
  <p class="kicker">Glossary · {i + 1} of {len(chunks)}</p>
{head}  <dl class="glossary">
{dl}
  </dl>
</article>""")
    return out


STUB = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8" /><meta http-equiv="refresh" content="0; url=book.html#{lid}" />
<title>0DTE: Dumb Traders Exist</title><link rel="canonical" href="book.html" /></head>
<body style="background:#0c1014;color:#e8edf2;font-family:system-ui,sans-serif;padding:24px">
This chapter is in the full book: <a href="book.html#{lid}" style="color:#c9b37a">0DTE: Dumb Traders Exist</a>.</body></html>
"""


STYLE = """
.page.cover{padding:0;overflow:hidden;border:0;background:#0a0f15;min-height:0}
.cover-img{display:block;width:100%;height:auto}
.titlepage{text-align:center;padding-top:110px}
.tp-big{font-size:72px;line-height:1;letter-spacing:-.02em}
.tp-acr{font-size:21px;margin:10px 0 18px}.tp-acr b{color:var(--gold);font-weight:500}
.tp-sub{font-style:italic;color:var(--muted)}
.tp-rule{width:48px;height:1px;background:var(--gold);margin:40px auto 16px}
.tp-by{font-family:ui-sans-serif,system-ui,sans-serif;font-size:12px;letter-spacing:.24em;text-transform:uppercase;color:var(--ink)}
.copyright p{font-size:12.5px;line-height:1.45;color:var(--muted)}
.copyright p b{color:var(--ink);font-weight:600}
.copyright p.kicker{font-size:10px;line-height:1.2;color:var(--gold);margin-bottom:12px}
.copyright h3{font-family:ui-sans-serif,system-ui,sans-serif;font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--gold);margin:14px 0 4px;font-weight:600}
.dedication{display:flex;flex-direction:column;justify-content:center;text-align:center;font-style:italic}
article.page.dedication.on{display:flex}
.dedication p{font-size:18px}
.backcover{background:linear-gradient(180deg,#141c26,#0d141c)}
.backcover h2{font-size:24px}
.backcover p{font-size:14.5px}
.bc-foot{display:flex;justify-content:space-between;border-top:1px solid var(--line);padding-top:10px;margin-top:16px;font-family:ui-sans-serif,system-ui,sans-serif;font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim)}
.cover .big{font-size:78px;line-height:1;letter-spacing:-.02em;margin:18px 0 6px}
.cover .dte{display:flex;justify-content:center;gap:10px;font-size:22px;margin-bottom:22px}
.cover .dte b{color:var(--gold);font-weight:500}
.cover-art{width:100%;max-width:300px;margin:6px auto 18px;display:block}
.cover .sub{font-size:16px;color:var(--muted);font-style:italic;margin-bottom:26px}
.opener{text-align:left;padding-top:120px}
.ch-num{font-size:84px;line-height:1;color:#24303c;margin:4px 0 14px}
.ch-blurb{color:var(--muted)}
nav.toc{display:flex;flex-direction:column;margin:6px 0 14px}
nav.toc a{display:flex;gap:12px;align-items:baseline;padding:5px 2px;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink)}
nav.toc a span{font-family:ui-sans-serif,system-ui,sans-serif;font-size:11px;color:var(--gold);min-width:20px}
nav.toc a b{font-weight:500;font-size:15px}
nav.toc .part{font-family:ui-sans-serif,system-ui,sans-serif;font-size:9.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);margin:12px 0 2px}
nav.toc .part:first-child{margin-top:0}
nav.toc a:hover b{color:var(--gold)}
a.dl{display:block;text-align:center;margin:4px 0 14px;padding:12px;border:1px solid var(--gold);border-radius:10px;color:var(--gold);text-decoration:none;font-family:ui-sans-serif,system-ui,sans-serif;font-size:14px}
a.dl:hover{background:rgba(201,179,122,.08)}
a.dl.ghost{border-color:var(--line);color:var(--muted)}
.print-only{display:none!important}
a.dl.req{display:block;text-align:center}
.dl.soon{display:block;text-align:center;margin:4px 0 14px;padding:12px;border:1px dashed var(--line);border-radius:10px;color:var(--muted);font-family:ui-sans-serif,system-ui,sans-serif;font-size:14px}
svg.lk-ic{width:13px;height:13px;flex:none;fill:none;stroke:var(--dim);stroke-width:1.4}
svg.lk-ic rect{fill:var(--dim);fill-opacity:.25}
nav.toc a.locked b{color:var(--muted)}
nav.toc a.locked svg{margin-left:auto}
.lk-list{display:flex;flex-direction:column;margin:6px 0 16px}
.lk{display:flex;gap:12px;align-items:flex-start;padding:9px 2px;border-bottom:1px solid var(--line)}
.lk>span{font-family:ui-sans-serif,system-ui,sans-serif;font-size:11px;color:var(--gold);min-width:20px;padding-top:3px}
.lk>div{flex:1}
.lk b{font-weight:500;font-size:15px}
.lk p{margin:2px 0 0;font-size:13px;line-height:1.4;color:var(--muted)}
.lk svg{margin-top:4px}
.scen h2{margin-bottom:8px}
p.sq{font-weight:600;color:var(--ink)}
ol.choices{list-style:none;padding:0;margin:8px 0 14px}
ol.choices li{display:flex;gap:12px;align-items:baseline;padding:8px 2px;border-bottom:1px solid var(--line)}
ol.choices li b{font-family:ui-sans-serif,system-ui,sans-serif;font-size:12px;color:var(--gold);min-width:14px}
h3.fx-h{font-family:ui-sans-serif,system-ui,sans-serif;font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--gold);margin:14px 0 4px;font-weight:600}
.fx{display:grid;grid-template-columns:1fr 1.15fr;gap:2px 10px;padding:6px 0;border-bottom:1px solid var(--line);font-size:13px;line-height:1.35}
.fx span{color:var(--muted)}.fx b{font-weight:500;color:var(--ink)}
.fx i{grid-column:2;font-style:normal;font-size:11px;color:var(--dim)}
.ans{border-bottom:1px solid var(--line);padding:4px 0 10px;margin-bottom:8px}
.ans:last-child{border-bottom:0}
.ans p{font-size:14px;line-height:1.45}
p.ans-h{font-size:16px;color:var(--ink);margin-bottom:2px}
p.ans-h span{font-family:ui-sans-serif,system-ui,sans-serif;font-size:11px;color:var(--gold);margin-right:10px}
p.ans-h b{float:right;font-family:ui-sans-serif,system-ui,sans-serif;color:var(--gold);font-weight:600}
p.ans-c{font-style:italic;color:var(--muted);margin-top:0}
p.ans-ref{font-family:ui-sans-serif,system-ui,sans-serif;font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim)}
.gl-ch{font-family:ui-sans-serif,system-ui,sans-serif;font-size:9.5px;letter-spacing:.08em;color:var(--dim);font-weight:400;margin-left:6px}
p.fine a{color:var(--muted)}
.prog{flex:1;height:4px;background:#2a3542;border-radius:2px;overflow:hidden}
.prog i{display:block;height:100%;background:var(--gold);width:0}
header.top a{color:inherit;text-decoration:none;white-space:nowrap}
header.top{gap:14px}
#where{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.toplinks{display:flex;gap:14px}
@media print{
  .web-only{display:none!important}
  .print-only{display:block!important}
  @page{margin:0}
  html,body{background:var(--bg)}
  header.top,nav.bar{display:none}
  .wrap{max-width:none;min-height:0}
  .stage{padding:14px 16px}
  article.page,article.page.cover{display:block !important;break-after:page;break-inside:avoid;min-height:0;border:0;background:transparent}
  article.page:last-child{break-after:auto}
  .opener{padding-top:160px}
  article.page.dedication{display:flex !important;min-height:600px}
  .page.cover{padding:0 !important}
}
"""

NAV = """<nav class="bar">
  <button id="prev" type="button" aria-label="Previous page">&larr;</button>
  <div class="prog"><i id="prog"></i></div>
  <span class="pg" id="pg"></span>
  <button id="next" type="button" aria-label="Next page">&rarr;</button>
</nav>
</div>
<script>
const pages=[...document.querySelectorAll("article.page")];
const TITLES=__TITLES__;
const pg=document.getElementById("pg"),prev=document.getElementById("prev"),next=document.getElementById("next"),prog=document.getElementById("prog"),where=document.getElementById("where");
let i=0;
function save(){try{localStorage.setItem("dte-book-page",String(i))}catch(e){}}
function show(n,noSave){i=Math.max(0,Math.min(pages.length-1,n));pages.forEach((p,k)=>p.classList.toggle("on",k===i));
  pg.textContent=(i+1)+" / "+pages.length;prog.style.width=(100*(i+1)/pages.length)+"%";prev.disabled=i===0;next.disabled=i===pages.length-1;
  const ch=pages[i].dataset.ch;where.textContent=TITLES[ch]||"";
  history.replaceState(null,"","#p"+(i+1));window.scrollTo(0,0);if(!noSave)save();}
function go(id){const k=pages.findIndex(p=>p.id===id);if(k>=0)show(k)}
prev.onclick=()=>show(i-1);next.onclick=()=>show(i+1);
document.querySelectorAll("[data-go]").forEach(a=>a.addEventListener("click",e=>{e.preventDefault();go(a.dataset.go)}));
document.getElementById("toc-link").addEventListener("click",e=>{e.preventDefault();go("contents")});
document.addEventListener("keydown",e=>{if(e.key==="ArrowRight"){e.preventDefault();show(i+1)}if(e.key==="ArrowLeft")show(i-1)});
let x0=null,y0=null;const st=document.querySelector(".stage");
st.addEventListener("touchstart",e=>{if(e.target.closest("svg"))return;x0=e.changedTouches[0].screenX;y0=e.changedTouches[0].screenY},{passive:true});
st.addEventListener("touchend",e=>{if(x0==null)return;const dx=e.changedTouches[0].screenX-x0,dy=e.changedTouches[0].screenY-y0;if(Math.abs(dx)>Math.abs(dy)){if(dx<-40)show(i+1);if(dx>40)show(i-1)}x0=null});
let start=0;const m=location.hash.match(/^#p(\\d+)$/);
if(m)start=+m[1]-1;else if(location.hash.length>1){const k=pages.findIndex(p=>p.id===location.hash.slice(1));if(k>=0)start=k}
else{try{start=+(localStorage.getItem("dte-book-page")||0)||0}catch(e){}}
show(start,true);
window.addEventListener("hashchange",()=>{const h=location.hash.slice(1),m=h.match(/^p(\\d+)$/);if(m)show(+m[1]-1);else go(h)});
</script>
<script src="tape-notes-charts.js"></script>
</body>
</html>
"""


def main():
    gloss = glossary_pages()
    chapters = {it["n"]: chapter_pages(it) for it in BOOK_CH}
    for full in (True, False):
        pages = front(full)
        for k, (_, ns) in enumerate(BOOK_PARTS, 1):
            for n in ns:
                if full or n in FREE_CHAPTERS:
                    pages += chapters[n]
            if full:
                pages += scenario_pages(k)
        if full:
            pages += formula_pages() + answer_pages()
        else:
            pages += locked_pages()
        pages += gloss + back(full) + [back_cover(full)]
        write(pages, full)
    for it in ISSUES:
        if it["n"] not in FREE_CHAPTERS:
            (ROOT / f"tape-notes-{it['n']:02d}.html").write_text(STUB.format(lid=locked_id(it["n"])))
    print(f"[build_book] chapter pages after Part 1 replaced by redirects")


def write(pages, full):
    titles = {"0": "", "99": "The end", "G": "Glossary", "L": "In the full book",
              "Q": "Check yourself", "F": "Formula sheet", "A": "Answers"}
    titles.update({str(it["n"]): f'Ch {it["n"]} · {it["title"]}' for it in BOOK_CH})
    import json
    desc = (f"{SUB}." if full else
            f"{SUB}. Part 1 free from The Options Desk; the full book is on Amazon. Education only, not advice.")
    head = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(TITLE)}</title>
  <meta name="description" content="{html.escape(desc)}" />
  <link rel="stylesheet" href="tape-notes.css" />
  <link rel="stylesheet" href="tape-notes-charts.css" />
  <style>{STYLE}</style>
</head>
<body>
<div class="wrap">
<header class="top"><a href="#contents" id="toc-link">Dumb Traders Exist</a><span id="where"></span></header>
<div class="stage">
"""
    body = "\n\n".join(pages)
    out = head + body + "\n</div>\n" + NAV.replace("__TITLES__", json.dumps(titles))
    name = "book-full.html" if full else "book.html"
    if not full:
        out = out.replace('localStorage.setItem("dte-book-page"', 'localStorage.setItem("dte-book-free-page"').replace(
            'localStorage.getItem("dte-book-page")', 'localStorage.getItem("dte-book-free-page")')
    (ROOT / name).write_text(out)
    print(f"[build_book] wrote {name} ({len(pages)} pages)")


if __name__ == "__main__":
    main()
