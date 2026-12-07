#!/usr/bin/env python3
"""
build_book.py -- assembles the Tape Notes into one book: "0DTE: Dumb Traders Exist".

Added 12/7 (user: "make it like a book ... totally free, only rely on tips",
title "Dumb Traders Exist"). Reads the finished chapter pages
tape-notes-01.html ... (text from build_tape_notes.py, charts from
tape_notes_charts.py) and writes:

    book.html    the whole book as one flip-through page: cover, foreword,
                 contents, a title page per chapter, the chapters, the end
                 (tips + PDF download). Remembers the reader's page.
    book.pdf     is made from book.html by scripts/build_book_pdf.js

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

TITLE = "0DTE: Dumb Traders Exist"
SUB = "Same-day options, explained for the rest of us"
EDITION = "First edition · December 2026"
TIPS = [("SOL", "CMxhzYabaGiuDjx7pv99Y5pucxtSn9HKnmSVqfnkH2Pj"),
        ("ETH", "0xfD6b122cFfF907870F250617f881FCB231509b7E"),
        ("Cash App", "$elCryptoGuap0")]
PARTS = [("Part 1 · The basics", [1, 2, 3, 4]), ("Part 2 · Price and time", [5, 6, 7]),
         ("Part 3 · Structures and the bell", [8, 9]), ("Part 4 · Your own trades", [10, 11, 12]),
         ("Part 5 · The market and the odds", [13, 14, 15])]
SITE = "https://theoptionsdesk.github.io/the-options-desk/"

ART = re.compile(r'<article class="page(?: on)?">.*?</article>', re.S)


def chapter_pages(it):
    n = it["n"]
    src = (ROOT / f"tape-notes-{n:02d}.html").read_text()
    pages = ART.findall(src)
    out = []
    for p in pages:
        p = p.replace('<article class="page on">', '<article class="page">')
        p = re.sub(r'\s*<a class="next"[^>]*>.*?</a>', "", p, flags=re.S)
        p = re.sub(r'kicker">Tape Notes · (\d\d)', lambda m: f'kicker">Chapter {int(m.group(1))} · Start', p)
        p = re.sub(r"Issue (\d\d)", lambda m: f"Chapter {int(m.group(1))}", p)
        p = re.sub(r"\b([Tt])his issue\b", r"\1his chapter", p)
        p = p.replace("first issue", "first chapter").replace("Terms from this issue", "Terms from this chapter")
        p = p.replace('<article class="page">', f'<article class="page" data-ch="{n}">', 1)
        out.append(p)
    opener = (f'<article class="page opener" data-ch="{n}" id="ch{n}">\n'
              f'  <p class="kicker">Chapter {n}</p>\n  <div class="ch-num">{n:02d}</div>\n'
              f'  <h1>{html.escape(it["title"])}</h1>\n  <p class="ch-blurb">{html.escape(it["blurb"], quote=False)}</p>\n</article>')
    return [opener] + out


def tips_block():
    rows = "\n".join(f'    <div class="tip"><span>{k}</span><code>{html.escape(v)}</code></div>' for k, v in TIPS)
    return f'  <div class="tips">\n{rows}\n  </div>'


def front():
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
  <p>© 2026 The Options Desk. {EDITION}.<br>Free to read and to share in full, unchanged, with credit. Not for resale.<br>{SITE}</p>
  <h3>Written with AI</h3>
  <p>This book was written with the help of artificial intelligence. The text and charts were drafted by Claude, an AI model made by Anthropic, at the direction of The Options Desk, which planned the book and is responsible for what it says. AI can make mistakes; if you find one, please tell us so we can fix it in the next edition.</p>
  <h3>Not financial advice</h3>
  <p>This book is for education and entertainment only. It explains how options work; it does not recommend buying or selling any security or using any strategy, and it is not investment, tax or legal advice. The author is not a registered investment adviser or broker-dealer. Options involve substantial risk and are not suitable for every investor; same-day options can lose their entire value within minutes. Before trading options, read <i>Characteristics and Risks of Standardized Options</i>, the options disclosure document published by the Options Clearing Corporation.</p>
  <h3>About the charts and examples</h3>
  <p>Charts marked “Model” are calculated illustrations, not market data or forecasts. Prices, trades and journal entries marked “Example” are invented. Real-data charts carry their date. Past performance does not guarantee future results.</p>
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
  <p>It explains how the instrument works: prices, time, costs, odds. It never says what to trade, when, or how much. There are no setups or signals in here.</p>
  <div class="box"><b>Free:</b> the whole book, on the site and as a PDF. If it helped, tips keep it going. They're on the last page.</div>
</article>"""
    by_n = {it["n"]: it for it in ISSUES}
    toc_rows = []
    for part, ns in PARTS:
        toc_rows.append(f'    <div class="part">{html.escape(part)}</div>')
        toc_rows += [f'    <a href="#ch{n}" data-go="ch{n}"><span>{n:02d}</span><b>{html.escape(by_n[n]["title"])}</b></a>' for n in ns]
    toc_rows = "\n".join(toc_rows)
    toc = f"""<article class="page" data-ch="0" id="contents">
  <p class="kicker">Contents</p>
  <h2>{len(ISSUES)} chapters</h2>
  <nav class="toc">
{toc_rows}
    <div class="part">After</div>
    <a href="#end" data-go="end"><span>··</span><b>The end, tips and the PDF</b></a>
  </nav>
</article>"""
    return [cover, title, rights, dedication, foreword, toc]


BLURB = [
    "Same-day options are the fastest-growing corner of the stock market, and most people learn them the expensive way.",
    "This book is the cheap way. In fifteen short chapters and more than twenty-five charts, it explains what you're actually buying, why an option can lose money even when you called the direction right, what the bid/ask spread quietly costs, how the expected move is priced, what happens at the 3:00 bell, how losing streaks and position size interact, and who tends to win and lose at 0DTE.",
    "No setups. No signals. No guru. Just how the thing works, in plain English, from people honest enough to put “dumb traders” on the cover.",
]


def back_cover():
    paras = "\n".join(f"  <p>{html.escape(t, quote=False)}</p>" for t in BLURB)
    return f"""<article class="page backcover" data-ch="99" id="back">
  <p class="kicker">0DTE: Dumb Traders Exist</p>
  <h2>Here today, gone by 3:00.</h2>
{paras}
  <div class="bc-foot"><span>The Options Desk</span><span>Education · Personal finance</span></div>
  <p class="fine">Written with AI assistance. Not financial advice. Free.</p>
</article>"""


def back():
    return [f"""<article class="page" data-ch="99" id="end">
  <p class="kicker">The end (for now)</p>
  <h2>That's the book.</h2>
  <p>If you got this far, you know more about same-day options than most people trading them. That's the whole point.</p>
  <p>This book is free and stays free. No paywall, no email list. If it was worth something to you, a tip is how it keeps going (tap one to copy it):</p>
{tips_block()}
  <a class="dl" href="book.pdf" download>Download the free PDF</a>
  <p class="fine">Share it with anyone who's about to learn 0DTE the expensive way.</p>
  <p class="fine">Entertainment and education only. Not financial advice. Nothing here is a recommendation to buy or sell anything. Options involve risk and aren't suitable for everyone.</p>
  <p class="fine"><a href="index.html">Back to The Options Desk</a> · {SITE}</p>
</article>"""]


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
nav.toc a{display:flex;gap:12px;align-items:baseline;padding:6px 2px;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink)}
nav.toc a span{font-family:ui-sans-serif,system-ui,sans-serif;font-size:11px;color:var(--gold);min-width:20px}
nav.toc a b{font-weight:500;font-size:15px}
nav.toc .part{font-family:ui-sans-serif,system-ui,sans-serif;font-size:9.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);margin:12px 0 2px}
nav.toc .part:first-child{margin-top:0}
nav.toc a:hover b{color:var(--gold)}
.tips{border:1px solid var(--line);border-radius:10px;padding:4px 11px;margin:8px 0 12px;font-family:ui-sans-serif,system-ui,sans-serif}
.tip{display:flex;flex-direction:column;gap:2px;padding:8px 0;border-bottom:1px solid var(--line);cursor:pointer}
.tip:last-child{border-bottom:0}
.tip span{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim)}
.tip code{font-size:12px;color:var(--ink);word-break:break-all}
.tip.copied span::after{content:" · copied";color:var(--gold)}
a.dl{display:block;text-align:center;margin:4px 0 14px;padding:12px;border:1px solid var(--gold);border-radius:10px;color:var(--gold);text-decoration:none;font-family:ui-sans-serif,system-ui,sans-serif;font-size:14px}
a.dl:hover{background:rgba(201,179,122,.08)}
p.fine a{color:var(--muted)}
.prog{flex:1;height:4px;background:#2a3542;border-radius:2px;overflow:hidden}
.prog i{display:block;height:100%;background:var(--gold);width:0}
header.top a{color:inherit;text-decoration:none;white-space:nowrap}
header.top{gap:14px}
#where{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.toplinks{display:flex;gap:14px}
@media print{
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
document.querySelectorAll(".tip").forEach(t=>t.addEventListener("click",()=>{const v=t.querySelector("code").textContent;
  if(navigator.clipboard)navigator.clipboard.writeText(v).then(()=>{t.classList.add("copied");setTimeout(()=>t.classList.remove("copied"),1500)}).catch(()=>{})}));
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
    pages = front()
    for it in ISSUES:
        pages += chapter_pages(it)
    pages += back() + [back_cover()]
    titles = {"0": "", "99": "The end"}
    titles.update({str(it["n"]): f'Ch {it["n"]} · {it["title"]}' for it in ISSUES})
    import json
    head = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(TITLE)}</title>
  <meta name="description" content="{html.escape(SUB)}. A free book from The Options Desk. Education only, not advice." />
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
    (ROOT / "book.html").write_text(out)
    print(f"[build_book] wrote book.html ({len(pages)} pages)")


if __name__ == "__main__":
    main()
