#!/usr/bin/env python3
"""
build_book_print.py -- the Amazon formats of "0DTE: Dumb Traders Exist".

Added 12/8 (peer review: "the page size isn't a standard paperback size ...
the Kindle version needs a linked table of contents"). Reads the assembled
full edition, book-full.html (build_book.py), and writes:

  book-print.html / book-print.pdf   6 x 9 in paperback interior: white pages,
                                     text flows (no half-empty pages), chapters
                                     start on a new page, a contents page with
                                     page numbers, page numbers in the footer
  book.epub                          Kindle / EPUB 3: one file per chapter, a
                                     linked table of contents (nav + NCX), the
                                     cover, charts as images

All three hold the full, paid text: git-ignored, never committed or put on the
site (CLAUDE.md). The KDP paperback cover (a full wrap with spine) is separate.

Usage: python3 scripts/build_book.py && python3 scripts/build_book_print.py
Needs Playwright's Chromium (pre-installed in Claude cloud sessions), lxml, pypdf.
"""
import html
import json
import re
import subprocess
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

from lxml import etree
from lxml import html as lh
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_book import BOOK_CH, BOOK_PARTS, SUB, EDITION  # noqa: E402

SRC = ROOT / "book-full.html"
ART = re.compile(r'<article class="([^"]*)"([^>]*)>(.*?)</article>', re.S)
KICK = re.compile(r'class="kicker">([^<]*)<')
TITLES = {c["n"]: c["title"] for c in BOOK_CH}

# ------------------------------------------------------------------ sections

def sections():
    """[(key, kind, inner html)] in book order, without the cover, back cover
    and the screen contents pages. key marks the first section of each
    contents entry; kind drives page breaks."""
    out = []
    for cls, attrs, inner in ART.findall(SRC.read_text()):
        k = KICK.search(inner)
        kicker = html.unescape(k.group(1)) if k else ""
        if "cover" in cls.split() or "backcover" in cls.split() or kicker.startswith("Contents"):
            continue
        m = re.search(r'id="([^"]+)"', attrs)
        aid = m.group(1) if m else ""
        inner = re.sub(r'<script type="application/json" class="tn-data">.*?</script>', "", inner, flags=re.S)
        if re.fullmatch(r"Chapter \d+ · Start", kicker):
            # the opener just above already shows the chapter number and title
            inner = re.sub(r'\s*<p class="kicker">[^<]*</p>\s*<h1>.*?</h1>', "", inner, count=1, flags=re.S)
        extra = " ".join(c for c in cls.split() if c != "page")
        if "titlepage" in cls:
            out.append(("title", "own " + extra, inner))
        elif "copyright" in cls:
            out.append(("rights", "own " + extra, inner))
        elif "dedication" in cls:
            out.append(("dedication", "own " + extra, inner))
        elif kicker == "Before you start":
            out.append(("start", "new", inner))
        elif "opener" in cls:
            out.append((aid, "chapter " + extra, inner))
        elif aid.startswith("check-p") or aid in ("formulas", "answers", "glossary", "about", "end"):
            out.append((aid, "new", inner))
        else:
            out.append(("", ("flow " + extra).strip(), inner))
    return out


def toc_entries():
    """[(label, key, level)] for the printed and EPUB contents."""
    rows = [("Before you start", "start", 0)]
    for i, (part, ns) in enumerate(BOOK_PARTS, 1):
        rows.append((part, "", 1))
        rows += [(f"{n} · {TITLES[n]}", f"ch{n}", 0) for n in ns]
        if i <= 5:
            rows.append(("Check yourself", f"check-p{i}", 0))
    rows += [("Formula sheet", "formulas", 0), ("Answers to the scenarios", "answers", 0),
             ("Glossary", "glossary", 0), ("About the author", "about", 0)]
    return rows


# ------------------------------------------------------------------ print

PRINT_CSS = """
:root{--bg:#fff;--panel:#fff;--line:#d3d8de;--ink:#141414;--muted:#4e5660;--dim:#6b737c;--gold:#7a5c12;--good:#2e7d4f;--bad:#a4483f}
@page{size:6in 9in;margin:0.65in 0.7in 0.8in 0.7in}
html,body{background:#fff;color:#141414;font-family:"Bitstream Charter","Caladea","DejaVu Serif",Georgia,serif;margin:0}
.book{width:auto}
.sec{display:block;background:none;border:0;border-radius:0;padding:0;margin:0 0 15pt;min-height:0}
.sec.own{break-before:page;break-after:page}
.sec.new,.sec.chapter{break-before:page}
.sec.chapter{padding-top:0.9in}
p{font-size:10.6pt;line-height:1.48;color:#1b1b1b;margin:0 0 6.5pt}
p.fine{font-size:8.6pt;color:#555}
li{font-size:10.4pt;line-height:1.45;color:#1b1b1b;margin:0 0 4pt}
h1{font-size:21pt;font-weight:500;margin:0 0 9pt;break-after:avoid}
h2{font-size:14.5pt;font-weight:500;margin:0 0 7pt;break-after:avoid}
.kicker{font-size:7pt;color:var(--gold);break-after:avoid;margin:0 0 4pt}
.box{border:1px solid #cfd5dc;background:#f6f7f8;font-size:9pt;break-inside:avoid}
.box b{color:#5e470d}
table{font-size:8.6pt;break-inside:avoid}
th,td{color:#1b1b1b;border-bottom-color:#d9dde2}
th{color:#555}
.lv{break-inside:avoid;font-size:8.8pt;border-color:#cfd5dc}
.lv div{border-bottom-color:#e1e5ea}
.mock-ticket{border-color:#cfd5dc;background:#f6f7f8;font-size:8.6pt;break-inside:avoid}
.mock-ticket .mt-val{color:#141414}
.mock-ticket .mt-lab{white-space:nowrap;padding-right:8pt}
.term{color:inherit;border-bottom:0}
dl.glossary dt{font-size:9pt;color:#5e470d}
dl.glossary dd{font-size:9.6pt;color:#1b1b1b}
dl.glossary dt,dl.glossary dd{break-inside:avoid}
dl.glossary dt{display:inline;margin:0;font-family:inherit;font-size:9.6pt;font-weight:700;color:#5e470d}
dl.glossary dt::after{content:" — ";font-weight:400;color:#6b737c}
dl.glossary dd{display:inline;margin:0}
dl.glossary dd::after{content:"";display:block;margin-bottom:4.5pt}
.sec.tight p,.sec.tight li{line-height:1.38;margin-bottom:4.5pt}
.sec.tight{margin-bottom:10pt}
.sec.tight .tn-chart{margin:5pt auto 7pt}
.sec.tighter p,.sec.tighter li{font-size:10.1pt;line-height:1.33;margin-bottom:3.5pt}
.sec.tighter{margin-bottom:7pt}
.sec.tighter h2{margin-bottom:4pt}
.sec.tighter .tn-chart{max-width:3.9in;margin:4pt auto 5pt}
.sec.tighter table,.sec.tighter .ans p,.sec.tighter ol.choices li{font-size:8.3pt}
.sec.tighter dl.glossary dt,.sec.tighter dl.glossary dd{font-size:9pt}
.sec.tighter dl.glossary dd::after{margin-bottom:3pt}
.sec.tightest p,.sec.tightest li{font-size:9.9pt;line-height:1.3;margin-bottom:3pt}
.sec.tightest .tn-chart{max-width:3.5in;margin:3pt auto 4pt}
.sec.tightest .tn-chart figcaption{font-size:7.4pt}
.sec.tightest{margin-bottom:5pt}
.sec.chapter.tighter{padding-top:0.6in}
.sec.chapter.tightest{padding-top:0.3in}
.sec.tightest h2{font-size:13.5pt}
.sec.tightest .mock-ticket{font-size:8.2pt;padding-top:4pt;padding-bottom:4pt}
.sec.tightest .mt-row{padding-top:1.5pt;padding-bottom:1.5pt}
.sec.tightest td,.sec.tightest th{padding-top:2pt;padding-bottom:2pt}
.sec.tightest .tn-chart{max-width:3.3in}
.tn-chart{background:#fff;border:1px solid #cfd5dc;break-inside:avoid;max-width:4.3in;margin:8pt auto 10pt}
.tn-title{color:#141414}
.tn-legend,.tn-legend span{color:#333}
.tn-chart figcaption{color:#444;font-size:7.8pt}
.tn-chart .ax{fill:#555}
.tn-chart svg [fill="#d5dde6"]{fill:#222}
.tn-chart svg [fill="#8b9aab"]{fill:#555}
.tn-chart svg [fill="#5e6d7c"]{fill:#666}
.tn-chart svg [stroke="#24303c"]{stroke:#e1e5ea}
.tn-chart svg [stroke="#141a21"]{stroke:#fff}
.tn-chart svg [stroke="#8b9aab"]{stroke:#8a929b}
.tn-chart svg [fill="#141a21"],.tn-chart svg [fill="#11171d"]{fill:#fff}
.tn-chart svg [fill="#1a222b"],.tn-chart svg [fill="#1c242e"]{fill:#eef0f3}
.tn-chart [style*="background:#1c242e"],.tn-chart [style*="background:#1a222b"],.tn-chart [style*="background:#11171d"],.tn-chart [style*="background:#2a3542"]{background:#eef0f3!important}
.tn-chart [style*="color:#d5dde6"],.tn-chart [style*="color:#e8edf2"]{color:#222!important}
.ex-tag{color:#555;border-color:#cfd5dc}
.titlepage{text-align:center;padding-top:2.2in}
.tp-big{font-size:60pt}
.tp-rule{background:#7a5c12}
.tp-by{color:#141414}
.copyright{padding-top:.3in}
.copyright p{font-size:8.4pt;color:#333;line-height:1.42}
.copyright p b{color:#141414}
.sec.dedication{display:block;text-align:center;padding-top:3in;font-style:italic}
.dedication p{font-size:13pt}
.ch-num{color:#d3d8de;font-size:60pt}
.ch-blurb{color:#4e5660}
ol.choices li{break-inside:avoid;border-bottom-color:#e1e5ea}
.ans{break-inside:avoid;border-bottom-color:#e1e5ea}
.ans p{font-size:9.6pt}
p.ans-h{font-size:11pt;color:#141414}
.fx{break-inside:avoid;font-size:9pt;border-bottom-color:#e1e5ea}
.fx b{color:#141414}
p.sq{color:#141414}
.mk{font-size:1px;color:#fff;line-height:0}
.sym{font-family:"DejaVu Sans",sans-serif;font-size:.92em}
.nb{white-space:nowrap}
nav.ptoc{font-size:10pt}
nav.ptoc .row{display:flex;align-items:baseline;gap:6pt;padding:2.2pt 0}
nav.ptoc .row b{font-weight:400;flex:none;max-width:85%}
nav.ptoc .row i{flex:1;border-bottom:1px dotted #9aa1a9;margin-bottom:3pt}
nav.ptoc .row span{flex:none;font-variant-numeric:tabular-nums}
nav.ptoc .part{font-family:ui-sans-serif,system-ui,sans-serif;font-size:7pt;letter-spacing:.14em;text-transform:uppercase;color:#6b737c;margin:9pt 0 1pt}
.lk-ic,a.dl,.dl.soon{display:none}
a{color:inherit;text-decoration:none}
"""


def page_css():
    head = SRC.read_text().split("<style>", 1)[1].split("</style>", 1)[0]
    head = head.split("@media print", 1)[0]
    return ((ROOT / "tape-notes.css").read_text() + (ROOT / "tape-notes-charts.css").read_text()
            + head + PRINT_CSS)


SYM = re.compile("[\u2212\u00d7\u2248\u2264\u2265\u2192]")


def tidy_text(inner):
    """Text nodes only: wrap math symbols so they come from a TrueType font
    that keeps them in the PDF text layer (review: dropped − and ×), and keep
    hyphenated words on one line (review: "in-/the-money" split)."""
    def node(m):
        t = SYM.sub(lambda c: f'<span class="sym">{c.group(0)}</span>', m.group(1))
        t = re.sub(r"[A-Za-z0-9.$%]+(?:-[A-Za-z0-9.$%]+)+", lambda w: f'<span class="nb">{w.group(0)}</span>', t)
        return ">" + t + "<"
    parts = re.split(r"(<svg.*?</svg>)", inner, flags=re.S)
    return "".join(p if p.startswith("<svg") else re.sub(r">([^<]+)<", node, p) for p in parts)


LEVELS = ["", " tight", " tight tighter", " tight tighter tightest"]


def print_html(secs, pages=None, final=False, level=None):
    tightness = level or {}
    rows = []
    for label, key, level in toc_entries():
        if level:
            rows.append(f'<div class="part">{html.escape(label)}</div>')
        else:
            num = pages.get(key, "") if pages else "000"
            rows.append(f'<a class="row" href="#to-{key}"><b>{html.escape(label)}</b><i></i><span>{num}</span></a>')
    toc = ('<section class="sec new" id="toc"><p class="kicker">Contents</p><h2>Contents</h2>'
           f'<nav class="ptoc">{"".join(rows)}</nav></section>')
    body, n_fig, chap = [], 0, ""
    for key, kind, inner in secs:
        if key:
            chap = key
        kind += LEVELS[tightness.get(chap, 0)]
        mark = f'<span class="mk">@@{key}@@</span>' if key else ""

        def fig(m):
            nonlocal n_fig
            n_fig += 1
            return f'<figure class="tn-chart" id="fig-{n_fig}">'
        inner = re.sub(r'<figure class="tn-chart">', fig, inner)
        inner = tidy_text(inner)
        sid = f' id="to-{key}"' if key else ""
        body.append(f'<section class="sec {kind}"{sid} data-key="{key}">{mark}{inner}</section>')
        if key == "dedication":
            body.append(toc)
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>0DTE: Dumb Traders Exist</title>'
            f'<style>{page_css()}{".mk{visibility:hidden}" if final else ""}</style></head><body><div class="book">{"".join(body)}</div></body></html>')


NODE = r"""
const { chromium } = require('playwright');
const [src, pdf, figdir, nums] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + src);
  await p.pdf({ path: pdf, width: '6in', height: '9in', printBackground: true,
                preferCSSPageSize: true });
  if (figdir) {
    const q = await b.newPage({ viewport: { width: 520, height: 900 }, deviceScaleFactor: 2.5 });
    await q.goto('file://' + src);
    await q.addStyleTag({ content: '.tn-chart{max-width:480px!important;margin:0!important}' });
    const ids = await q.evaluate(() => [...document.querySelectorAll('figure.tn-chart')].map(f => f.id));
    for (const id of ids) await (await q.$('#' + id)).screenshot({ path: figdir + '/' + id + '.png' });
  }
  if (nums) {
    const list = JSON.parse(require('fs').readFileSync(nums, 'utf8'));
    const n = await b.newPage();
    await n.setContent('<html><head><style>@page{size:6in 9in;margin:0}body{margin:0}' +
      '.pg{width:6in;height:9in;position:relative;break-after:page}' +
      '.pg span{position:absolute;bottom:0.42in;left:0;right:0;text-align:center;font:9pt "Bitstream Charter",serif;color:#444}</style></head><body>' +
      list.map(x => '<div class="pg"><span>' + x + '</span></div>').join('') + '</body></html>');
    await n.pdf({ path: nums + '.pdf', width: '6in', height: '9in' });
  }
  await b.close();
})();
"""


def run_node(*args):
    with tempfile.NamedTemporaryFile("w", suffix=".js", dir=ROOT / "scripts", delete=False) as f:
        f.write(NODE)
        js = f.name
    try:
        subprocess.run(["node", js, *args], check=True)
    finally:
        Path(js).unlink()


def marker_pages(pdf):
    found = {}
    for i, pg in enumerate(PdfReader(pdf).pages, 1):
        for key in re.findall(r"@@([\w-]+)@@", pg.extract_text() or ""):
            found.setdefault(key, i)
    return found


def page_fill(pg):
    """Share of the text area used, from the lowest line of text (page numbers aren't stamped yet)."""
    ys = []
    pg.extract_text(visitor_text=lambda t, cm, tm, fd, fs: t.strip() and ys.append(tm[5] * cm[3] + cm[5]))
    top, bot = 0.65 * 72, 0.8 * 72
    return (9 * 72 - top - min(ys)) / (9 * 72 - top - bot) if ys else 0


def endings(pdf, pages):
    """{key: (pages used, fill of its last page)} for each contents entry."""
    reader = PdfReader(pdf)
    starts = sorted((v, k) for k, v in pages.items())
    return {key: (p1 - p0, page_fill(reader.pages[p1 - 2])) for (p0, key), (p1, _) in zip(starts, starts[1:]) if p1 - 1 > p0}


def build_print(secs, figdir):
    out_html, out_pdf = ROOT / "book-print.html", ROOT / "book-print.pdf"
    # short chapter endings get set tighter, then tighter still, until their
    # last page fills or they fold back (review: near-blank pages)
    # Each entry whose last page is under 40% full is tried at each level; it
    # keeps the level that uses the fewest pages, then fills its last page most
    # (chapters start on new pages, so entries don't affect each other).
    level, tried, done = {}, {}, set()
    for _ in range(len(LEVELS) + 1):
        out_html.write_text(print_html(secs, level=level))
        run_node(str(out_html), str(out_pdf), "", "")
        pages = marker_pages(out_pdf)
        bump = False
        for k, (span, fill) in endings(out_pdf, pages).items():
            if k in done:
                continue
            tried.setdefault(k, {})[level.get(k, 0)] = (span, -fill)
            if fill < 0.5 and level.get(k, 0) < len(LEVELS) - 1:
                level[k] = level.get(k, 0) + 1
                bump = True
            else:
                done.add(k)
        if not bump:
            break
    level = {k: min(t, key=t.get) for k, t in tried.items() if min(t, key=t.get)}
    out_html.write_text(print_html(secs, level=level))
    run_node(str(out_html), str(out_pdf), "", "")
    pages = marker_pages(out_pdf)
    print(f"[build_book_print] tightened: {dict(sorted(level.items())) or 'none'}")
    out_html.write_text(print_html(secs, pages, level=level))
    run_node(str(out_html), str(out_pdf), str(figdir), "")
    again = marker_pages(out_pdf)
    if again != pages:
        sys.exit(f"[build_book_print] contents page numbers moved between passes: {pages} vs {again}")
    n_check = len(PdfReader(out_pdf).pages)
    # final pass: same layout, markers not drawn, so they're not in the text layer (review)
    out_html.write_text(print_html(secs, pages, final=True, level=level))
    run_node(str(out_html), str(out_pdf), "", "")
    reader = PdfReader(out_pdf)
    left = sum(len(re.findall(r"@@[\w-]+@@", pg.extract_text() or "")) for pg in reader.pages)
    if len(reader.pages) != n_check or left:
        sys.exit(f"[build_book_print] final pass changed the layout or kept {left} markers")
    n = len(reader.pages)
    blank = {pages[k] for k in ("title", "rights", "dedication") if k in pages}
    chapter_starts = {v for k, v in pages.items() if re.fullmatch(r"ch\d+", k)}
    labels = ["" if (i in blank or i in chapter_starts) else str(i) for i in range(1, n + 1)]
    nums = figdir / "nums.json"
    nums.write_text(json.dumps(labels))
    run_node(str(out_html), str(figdir / "unused.pdf"), "", str(nums))
    stamps = PdfReader(str(nums) + ".pdf")
    # clone keeps Chromium's internal links from the contents page (review: linked contents)
    w = PdfWriter(clone_from=reader)
    for pg, st in zip(w.pages, stamps.pages):
        pg.merge_page(st)
    # bookmarks (review): parts as parents, entries under them
    parent = None
    for label, key, lvl in toc_entries():
        if lvl:
            first = next((pages[k] for l2, k, v in toc_entries()[toc_entries().index((label, key, lvl)) + 1:] if not v and k in pages), None)
            parent = w.add_outline_item(label, first - 1) if first else None
        elif key in pages:
            w.add_outline_item(label, pages[key] - 1, parent=parent if not key in ("start", "formulas", "answers", "glossary", "about") else None)
    w.page_mode = "/UseOutlines"
    w.add_metadata({"/Title": "0DTE: Dumb Traders Exist", "/Author": "The Options Desk", "/Subject": SUB})
    with open(out_pdf, "wb") as f:
        w.write(f)
    print(f"[build_book_print] wrote book-print.pdf ({n} pages, 6 x 9 in)")
    return pages


# ------------------------------------------------------------------ EPUB

EPUB_CSS = """
body{font-family:serif;line-height:1.45;margin:0 4%}
h1{font-size:1.6em;font-weight:normal;margin:1.2em 0 .5em}
h2{font-size:1.25em;font-weight:normal;margin:1.1em 0 .4em}
h3{font-size:.8em;text-transform:uppercase;letter-spacing:.1em;margin:1em 0 .3em}
.kicker{font-family:sans-serif;font-size:.7em;letter-spacing:.14em;text-transform:uppercase;color:#7a5c12;margin:1.6em 0 .2em}
p.fine{font-size:.85em;color:#555}
.box{border:1px solid #ccc;background:#f5f5f5;padding:.5em .7em;margin:.6em 0;font-size:.92em}
table{border-collapse:collapse;width:100%;font-size:.85em;margin:.6em 0}
th,td{border-bottom:1px solid #ddd;padding:.25em .3em;text-align:left}
th{font-size:.8em;text-transform:uppercase;color:#555}
.mock-ticket{border:1px solid #ccc;padding:.5em .7em;margin:.6em 0;font-size:.9em}
.mt-row{margin:.15em 0}.mt-lab{color:#666}.mt-lab:after{content:": "}.mt-val{font-weight:bold}
.ex-tag{font-family:sans-serif;font-size:.65em;text-transform:uppercase;letter-spacing:.08em;color:#666;border:1px solid #ccc;padding:0 .3em}
figure{margin:1em 0;text-align:center}figure img{max-width:100%}
figcaption{font-size:.8em;color:#444;text-align:left}
dt{font-weight:bold;margin-top:.6em}dd{margin:0 0 .2em}
.ch-num{font-size:3em;color:#bbb;margin:0}
.ch-blurb{font-style:italic;color:#555}
.titlepage{text-align:center;margin-top:3em}.tp-big{font-size:3.5em}
.dedication{text-align:center;font-style:italic;margin-top:4em}
ol.choices{list-style:none;padding:0}ol.choices li{margin:.3em 0}
.fx{margin:.3em 0;padding:.2em 0;border-bottom:1px solid #eee}.fx span{display:block;color:#555}.fx i{display:block;font-size:.85em;font-style:normal;color:#666}
.ans{border-bottom:1px solid #eee;padding-bottom:.4em}
p.ans-h span{color:#7a5c12;margin-right:.6em}
.term{font-style:normal}
.mk,.lk-ic{display:none}
nav ol{list-style:none;padding-left:0}nav ol ol{padding-left:1.2em}
"""


def xhtml(fragment, figdir, used):
    """HTML fragment -> well-formed XHTML body markup, charts swapped for images."""
    doc = lh.fragment_fromstring(fragment, create_parent="div")
    for fig in doc.xpath('//figure[contains(@class,"tn-chart")]'):
        fid = fig.get("id")
        title = "".join(fig.xpath('.//span[@class="tn-title"]//text()')) or "Chart"
        cap = fig.find("figcaption")
        new = etree.Element("figure")
        img = etree.SubElement(new, "img", src=f"images/{fid}.png", alt=title)
        used.add(fid)
        if cap is not None:
            c = etree.SubElement(new, "figcaption")
            c.text = (title + ". " if title else "") + cap.text_content()
        fig.getparent().replace(fig, new)
    for a in doc.xpath("//a"):
        a.attrib.pop("href", None)
        a.attrib.pop("data-go", None)
        a.tag = "span"
    for el in doc.xpath('//*[contains(@class,"mk")]'):
        el.getparent().remove(el)
    for svg in doc.xpath("//svg"):
        svg.getparent().remove(svg)
    s = "".join(etree.tostring(ch, method="xml", encoding="unicode") for ch in doc)
    return (doc.text or "") + s


def page_x(title, body):
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en" xml:lang="en">'
            f'<head><meta charset="utf-8"/><title>{html.escape(title)}</title>'
            '<link rel="stylesheet" type="text/css" href="style.css"/></head>'
            f'<body>{body}</body></html>')


def build_epub(secs, figdir):
    # group sections into files: front, each contents entry, everything after the last
    files, cur = [], None
    names = {"title": "Title page", "rights": "Copyright", "dedication": "Dedication"}
    for key, kind, inner in secs:
        if key in ("title", "rights", "dedication") or key in {k for _, k, lv in toc_entries() if k} or key == "end":
            cur = {"key": key, "parts": []}
            files.append(cur)
        cur["parts"].append((kind, inner))
    used, items, spine = set(), [], []
    bodies = {}
    for i, f in enumerate(files, 1):
        fname = f"s{i:03d}.xhtml"
        f["file"] = fname
        cls = {"title": "titlepage", "dedication": "dedication"}.get(f["key"], "")
        body = "".join(f'<section class="{cls}">' + xhtml(inner, figdir, used) + "</section>" for _, inner in f["parts"])
        if f["key"].startswith("ch"):
            body = body.replace('<section class="">', f'<section class="" id="{f["key"]}">', 1)
        bodies[fname] = body
    title_of = {k: l for l, k, lv in toc_entries() if k}
    title_of.update(names)
    title_of["end"] = "The end"
    # nav: parts as nested lists
    # front matter listed too (review), so the EPUB contents covers every page
    nav_rows, open_part = [f'<li><a href="{f["file"]}">{names[f["key"]]}</a></li>' for f in files if f["key"] in names], False
    for label, key, level in toc_entries():
        if level:
            if open_part:
                nav_rows.append("</ol></li>")
            nav_rows.append(f"<li><span>{html.escape(label)}</span><ol>")
            open_part = True
        else:
            fn = next(f["file"] for f in files if f["key"] == key)
            if key in ("formulas",) and open_part:
                nav_rows.append("</ol></li>")
                open_part = False
            nav_rows.append(f'<li><a href="{fn}">{html.escape(label)}</a></li>')
    if open_part:
        nav_rows.append("</ol></li>")
    # Kindle opens at the body-matter landmark: "Before you start", not Chapter 1 (review)
    start_file = next(f["file"] for f in files if f["key"] == "start")
    nav = page_x("Contents", '<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>' + "".join(nav_rows) + "</ol></nav>"
                 '<nav epub:type="landmarks" hidden="hidden"><ol>'
                 f'<li><a epub:type="toc" href="nav.xhtml">Contents</a></li>'
                 f'<li><a epub:type="bodymatter" href="{start_file}">Before you start</a></li>'
                 "</ol></nav>")
    book_id = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "the-options-desk/0dte-dumb-traders-exist/1"))
    navpoints = "".join(
        f'<navPoint id="np{i}" playOrder="{i}"><navLabel><text>{html.escape(title_of.get(f["key"], f["key"]))}</text></navLabel>'
        f'<content src="{f["file"]}"/></navPoint>' for i, f in enumerate(files, 1))
    ncx = ('<?xml version="1.0" encoding="utf-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
           f'<head><meta name="dtb:uid" content="{book_id}"/></head><docTitle><text>0DTE: Dumb Traders Exist</text></docTitle>'
           f"<navMap>{navpoints}</navMap></ncx>")
    out = ROOT / "book.epub"
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/style.css", EPUB_CSS)
        z.writestr("OEBPS/nav.xhtml", nav)
        z.writestr("OEBPS/toc.ncx", ncx)
        z.write(ROOT / "book" / "cover.jpg", "OEBPS/images/cover.jpg")
        z.writestr("OEBPS/cover.xhtml", page_x("Cover", '<section epub:type="cover" style="text-align:center">'
                                                   '<img src="images/cover.jpg" alt="Cover: 0DTE: Dumb Traders Exist" style="max-width:100%"/></section>'))
        items.append('<item id="cover-img" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>')
        items.append('<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>')
        spine.append('<itemref idref="cover" linear="no"/>')
        for f in files:
            z.writestr(f"OEBPS/{f['file']}", page_x(title_of.get(f["key"], "0DTE"), bodies[f["file"]]))
            fid = f["file"][:-6]
            items.append(f'<item id="{fid}" href="{f["file"]}" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="{fid}"/>')
            if f["key"] == "dedication":
                spine.append('<itemref idref="nav"/>')
        for fid in sorted(used):
            z.write(figdir / f"{fid}.png", f"OEBPS/images/{fid}.png")
            items.append(f'<item id="{fid}" href="images/{fid}.png" media-type="image/png"/>')
        items += ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                  '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                  '<item id="css" href="style.css" media-type="text/css"/>']
        opf = ('<?xml version="1.0" encoding="utf-8"?>'
               '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">'
               '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
               f'<dc:identifier id="bookid">{book_id}</dc:identifier><dc:title>0DTE: Dumb Traders Exist</dc:title>'
               f'<dc:creator>The Options Desk</dc:creator><dc:language>en</dc:language>'
               f'<dc:description>{html.escape(SUB)}</dc:description><dc:rights>© 2026 The Options Desk. All rights reserved.</dc:rights>'
               '<meta property="dcterms:modified">2026-12-08T00:00:00Z</meta><meta name="cover" content="cover-img"/>'
               f'</metadata><manifest>{"".join(items)}</manifest><spine toc="ncx">{"".join(spine)}</spine>'
               f'<guide><reference type="cover" title="Cover" href="cover.xhtml"/><reference type="toc" title="Contents" href="nav.xhtml"/>'
               f'<reference type="text" title="Before you start" href="{start_file}"/></guide></package>')
        z.writestr("OEBPS/content.opf", opf)
    print(f"[build_book_print] wrote book.epub ({len(files)} sections, {len(used)} chart images)")


def main():
    if not SRC.exists():
        sys.exit("[build_book_print] no book-full.html; run build_book.py first (needs private/)")
    secs = sections()
    with tempfile.TemporaryDirectory() as d:
        figdir = Path(d)
        build_print(secs, figdir)
        # reuse the print HTML's numbered figures for the EPUB
        build_epub(sections_with_fig_ids(secs), figdir)


def sections_with_fig_ids(secs):
    n = 0
    out = []
    for key, kind, inner in secs:
        def fig(m):
            nonlocal n
            n += 1
            return f'<figure class="tn-chart" id="fig-{n}">'
        out.append((key, kind, re.sub(r'<figure class="tn-chart">', fig, inner)))
    return out


if __name__ == "__main__":
    main()
