// build_book_pdf.js -- prints book.html to book.pdf (12/7).
// Phone-shaped pages (dark, like the site), one book page per PDF page.
// Run after scripts/build_book.py:  node scripts/build_book_pdf.js
// Needs Playwright with Chromium (preinstalled in Claude cloud sessions).
const path = require("path");
const { chromium } = require("playwright");

// Prints both editions: book.html -> book.pdf (free, Part 1, committed) and
// book-full.html -> book-full.pdf (full, git-ignored, for Amazon) if present.
const fs = require("fs");

(async () => {
  const root = path.resolve(__dirname, "..");
  const browser = await chromium.launch();
  for (const [src, dst] of [["book.html", "book.pdf"], ["book-full.html", "book-full.pdf"]]) {
    if (!fs.existsSync(path.join(root, src))) { console.log(`[build_book_pdf] no ${src}, skipped`); continue; }
    const page = await browser.newPage({ viewport: { width: 440, height: 900 } });
    await page.goto("file://" + path.join(root, src) + "#p1");
    await page.emulateMedia({ media: "print" });
    // one uniform page height: the tallest book page, so nothing splits
    const h = await page.evaluate(() => Math.max(...[...document.querySelectorAll("article.page")].map(p => p.getBoundingClientRect().height)));
    const H = Math.ceil(h + 40);
    await page.pdf({ path: path.join(root, dst), width: "440px", height: H + "px", printBackground: true,
                     margin: { top: "0", bottom: "0", left: "0", right: "0" } });
    console.log(`[build_book_pdf] wrote ${dst} (page 440x${H}px)`);
    await page.close();
  }
  await browser.close();
})();
