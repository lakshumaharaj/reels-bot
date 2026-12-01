// node renderer/render.mjs spec.json out.mp4 [--frames-only N]
// Renders the spec frame-by-frame in headless Chromium and pipes JPEGs into ffmpeg.
import { createRequire } from "module";
import { spawn } from "child_process";
import { once } from "events";
import { readFileSync } from "fs";
import { fileURLToPath, pathToFileURL } from "url";
import path from "path";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const here = path.dirname(fileURLToPath(import.meta.url));
const [specPath, outPath, ...rest] = process.argv.slice(2);
const spec = JSON.parse(readFileSync(specPath, "utf8"));
const fps = spec.fps || 30;
const total = Math.ceil(spec.duration * fps);
const stillAt = rest[0] === "--still" ? parseFloat(rest[1]) : null;
// --preview: outPath is a folder; renders one still per time in spec.preview_times + a layout audit
const preview = rest[0] === "--preview";

const launch = {};
if (process.env.CHROMIUM_PATH) launch.executablePath = process.env.CHROMIUM_PATH;
const browser = await chromium.launch(launch);
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
page.on("pageerror", (e) => console.error("[render] page error:", e.message));
await page.goto(pathToFileURL(path.join(here, "index.html")).href);
await page.evaluate(async (s) => { window.setup(s); await document.fonts.ready; }, spec);

if (preview) {
  const { mkdirSync, writeFileSync } = await import("fs");
  mkdirSync(outPath, { recursive: true });
  const audit = [];
  for (const [i, t] of (spec.preview_times || []).entries()) {
    await page.evaluate((tt) => window.renderAt(tt), t);
    await page.screenshot({ path: path.join(outPath, `still-${String(i).padStart(2, "0")}.jpg`), type: "jpeg", quality: 80, scale: "css" });
    audit.push(await page.evaluate(() => window.audit()));
  }
  writeFileSync(path.join(outPath, "audit.json"), JSON.stringify(audit));
  await browser.close();
  process.exit(0);
}

if (stillAt !== null) {
  await page.evaluate((t) => window.renderAt(t), stillAt);
  await page.screenshot({ path: outPath, type: "png" });
  await browser.close();
  process.exit(0);
}

const args = ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg", "-i", "-"];
if (spec.audio) args.push("-i", spec.audio);
// Instagram/YouTube-safe encode: H.264 High@4.1, yuv420p, AAC 48 kHz stereo, moov atom at the front
args.push("-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-r", String(fps),
          "-profile:v", "high", "-level", "4.1", "-maxrate", "12M", "-bufsize", "24M");
if (spec.audio) args.push("-af", "apad", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2");
args.push("-t", String(total / fps));
args.push("-movflags", "+faststart", outPath);
const ff = spawn("ffmpeg", args, { stdio: ["pipe", "inherit", "inherit"] });
let ffClosed = false;
const ffDone = new Promise((res, rej) => ff.on("close", (c) => { ffClosed = true; c === 0 ? res() : rej(new Error("ffmpeg exit " + c)); }));
ff.stdin.on("error", () => { ffClosed = true; });

const cdp = await page.context().newCDPSession(page);
const t0 = Date.now();
for (let f = 0; f < total; f++) {
  await page.evaluate((t) => window.renderAt(t), f / fps);
  const { data } = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 95, clip: { x: 0, y: 0, width: 1080, height: 1920, scale: 1 } });
  const buf = Buffer.from(data, "base64");
  if (ffClosed) throw new Error("ffmpeg stopped early");
  if (!ff.stdin.write(buf)) await Promise.race([once(ff.stdin, "drain"), ffDone.catch(() => {})]);
  if (f % (fps * 5) === 0) console.log(`[render] ${Math.round((f / total) * 100)}% (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
}
ff.stdin.end();
await ffDone;
await browser.close();
console.log(`[render] done: ${total} frames in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
