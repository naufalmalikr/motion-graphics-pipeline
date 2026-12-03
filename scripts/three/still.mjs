/**
 * Render individual stills (Gate 2, cover reference, debugging).
 *
 *   node scripts/three/still.mjs --scene <dir> --at 0,4.2,60 --out <dir> --prefix <name> \
 *     [--width 270 --height 480] [--port 8787] [--base-url ...]
 *
 * Each still is rendered twice with a short gap. Chrome may capture a cleared
 * WebGL buffer right after a compositor frame, so re-rendering the same t and
 * screenshotting the second pass is what makes a still deterministic.
 */
import fs from "node:fs";
import fsp from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");

const CHROME_ARGS = [
  "--no-sandbox",
  "--enable-gpu",
  "--use-angle=gl-egl",
  "--ignore-gpu-blocklist",
  "--hide-scrollbars",
  "--disable-lcd-text",
  "--font-render-hinting=none",
];

function usage() {
  console.log(`usage: node scripts/three/still.mjs --scene <dir> --at 0,4.2,60 --out <dir> --prefix <name>

  --scene <dir>        folder containing index.html + scene.js + timeline.json
  --at <list>          comma-separated times in seconds
  --out <dir>          output folder (created)
  --prefix <name>      file prefix: <out>/<prefix>-<t>.png
  --width <px>         still width (default 270)
  --height <px>        still height (default 480)
  --port <n>           server port (default 8787 / $PORT)
  --base-url <url>     full page URL, skips port/path resolution`);
}

function parseArgs(argv) {
  const out = { at: null, out: null, prefix: "still", width: 270, height: 480, port: Number(process.env.PORT || 8787), baseUrl: null };
  const need = (i, flag) => {
    if (i + 1 >= argv.length) {
      console.error(`ERROR: ${flag} needs a value.`);
      process.exit(2);
    }
    return argv[i + 1];
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    switch (a) {
      case "--scene": out.scene = need(i, a); i++; break;
      case "--at": out.at = need(i, a); i++; break;
      case "--out": out.out = need(i, a); i++; break;
      case "--prefix": out.prefix = need(i, a); i++; break;
      case "--width": out.width = Number(need(i, a)); i++; break;
      case "--height": out.height = Number(need(i, a)); i++; break;
      case "--port": out.port = Number(need(i, a)); i++; break;
      case "--base-url": out.baseUrl = need(i, a); i++; break;
      case "-h":
      case "--help":
        usage();
        process.exit(0);
      default:
        console.error(`ERROR: unknown argument: ${a}`);
        process.exit(2);
    }
  }
  if (!out.scene || !out.at || !out.out) {
    console.error("ERROR: --scene, --at and --out are required.");
    usage();
    process.exit(2);
  }
  out.scene = path.resolve(ROOT, out.scene);
  out.out = path.resolve(ROOT, out.out);
  out.width = Math.max(1, Math.round(out.width));
  out.height = Math.max(1, Math.round(out.height));
  return out;
}

function pageUrl(sceneDir, port) {
  const rel = path.relative(ROOT, sceneDir);
  const urlPath = rel.split(path.sep).map(encodeURIComponent).join("/");
  return `http://127.0.0.1:${port}/${urlPath}/index.html`;
}

const args = parseArgs(process.argv.slice(2));
const times = args.at.split(",").map((s) => Number(s.trim())).filter((n) => Number.isFinite(n));
if (!times.length) {
  console.error("ERROR: --at needs at least one number.");
  process.exit(2);
}

const url = args.baseUrl || pageUrl(args.scene, args.port);
const W = args.width;
const H = args.height;

await fsp.mkdir(args.out, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME || "/usr/bin/google-chrome",
  headless: true,
  args: CHROME_ARGS,
});

let exitCode = 0;
try {
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });

  const pageErrors = [];
  page.on("pageerror", (e) => {
    pageErrors.push(e.message);
    console.error(`PAGEERR ${e.message}`);
  });
  page.on("console", (m) => {
    const text = m.text();
    // Chrome logs every failed subresource as a console error without naming it.
    // Real 404s are caught by the `response` handler below, which knows the URL.
    if (text.startsWith("Failed to load resource")) return;
    if (m.type() === "error" || text.startsWith("PLATE")) console.error(`CONSOLE ${text}`);
  });
  page.on("response", (res) => {
    if (res.status() < 400) return;
    const p = new URL(res.url()).pathname;
    // Optional by design: parts.json is absent until stage 3 authors a GLB.
    if (/\/(parts\.json|favicon\.ico)$/.test(p)) return;
    console.error(`HTTP ${res.status()} ${p}`);
    pageErrors.push(`HTTP ${res.status()} ${p}`);
  });

  const q = new URLSearchParams({ w: String(W), h: String(H), ss: "1", fps: "30" });
  const withQuery = `${url}${url.includes("?") ? "&" : "?"}${q}`;
  await page.goto(withQuery, { waitUntil: "load", timeout: 60000 });

  try {
    await page.waitForFunction("window.__ready === true || window.__error !== null", { timeout: 90000 });
  } catch {
    const err = await page.evaluate(() => window.__error).catch(() => null);
    console.error("ERROR: timeout waiting for window.__ready (90 s).");
    if (err) console.error(`window.__error: ${err}`);
    throw new Error("page never became ready");
  }
  const initError = await page.evaluate(() => window.__error);
  if (initError) throw new Error(`page init failed: ${initError}`);

  const clip = { x: 0, y: 0, width: W, height: H };
  for (const t of times) {
    const landed = await page.evaluate((tt) => window.renderAt(tt), t);
    await new Promise((r) => setTimeout(r, 90));
    await page.evaluate((tt) => window.renderAt(tt), t);

    const name = `${args.prefix}-${String(t).replace(/\./g, "_")}.png`;
    const file = path.join(args.out, name);
    await page.screenshot({ path: file, type: "png", clip });
    const size = fs.statSync(file).size;
    const shot = landed && landed.shot ? landed.shot : "?";
    console.log(`${file}  t=${t}s  shot=${shot}  ${W}×${H}  ${(size / 1024).toFixed(0)} kB`);
  }

  if (pageErrors.length) throw new Error(`page error: ${pageErrors[0]}`);
} catch (e) {
  console.error(`ERROR: ${e.message}`);
  exitCode = 1;
} finally {
  await browser.close().catch(() => {});
}

process.exit(exitCode);
