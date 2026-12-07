// build_book_cover.js -- renders book/cover.html to book/cover.jpg (12/7).
// 1600x2560 px, the size Amazon KDP recommends for ebook covers (1.6:1).
// Usage: node scripts/build_book_cover.js
const path = require("path");
const { chromium } = require("playwright");
(async () => {
  const root = path.resolve(__dirname, "..");
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: 400, height: 640 }, deviceScaleFactor: 4 });
  await pg.goto("file://" + path.join(root, "book", "cover.html"));
  await pg.waitForTimeout(300);
  await pg.screenshot({ path: path.join(root, "book", "cover.jpg"), type: "jpeg", quality: 90 });
  console.log("[build_book_cover] wrote book/cover.jpg (1600x2560)");
  await b.close();
})();
