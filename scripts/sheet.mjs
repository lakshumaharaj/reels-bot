// node scripts/sheet.mjs page.html out.png width  -> screenshot of the drawing library's contact sheet
import { createRequire } from "module";
import { pathToFileURL } from "url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const [html, out, width] = process.argv.slice(2);
const launch = {};
if (process.env.CHROMIUM_PATH) launch.executablePath = process.env.CHROMIUM_PATH;
const browser = await chromium.launch(launch);
const page = await browser.newPage({ viewport: { width: parseInt(width, 10) || 1760, height: 480 } });
await page.goto(pathToFileURL(html).href);
await page.screenshot({ path: out, fullPage: true });
await browser.close();
