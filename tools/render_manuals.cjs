const path = require("path");
const { pathToFileURL } = require("url");
const playwright = require(process.env.DMS_PLAYWRIGHT_PATH || "playwright");
(async () => {
 const root = path.resolve(__dirname, "..", "docs", "bilingual");
 const browser = await playwright.chromium.launch({headless:true, executablePath:process.env.DMS_CHROME_PATH});
 try {
  for (const lang of ["fa","en"]) {
   const page = await browser.newPage();
   await page.goto(pathToFileURL(path.join(root, "DMS-Guide-"+lang+".html")).href);
   await page.evaluate(() => document.fonts.ready);
   await page.pdf({path:path.join(root,"DMS-Guide-"+lang+".pdf"),format:"A4",printBackground:true,preferCSSPageSize:true,displayHeaderFooter:true,headerTemplate:"<span></span>",footerTemplate:"<div style=\"width:100%;font-size:9px;text-align:center;color:#567\">DMS · <span class=\"pageNumber\"></span> / <span class=\"totalPages\"></span></div>"});
   await page.close();
  }
 } finally { await browser.close(); }
})().catch(err=>{console.error(err);process.exit(1)});
