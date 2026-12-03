/**
 * Render plate frames with Chrome headless + WebGL2.
 *
 *   node scripts/three/render.mjs --scene production/<slug>/02-three --out production/<slug>/03-plate \
 *     [--first 1] [--last N] [--fps 30] [--width 1080] [--height 1920] \
 *     [--supersample 1] [--antialias 1] [--resume] [--range A-B] \
 *     [--dry-run] [--scene-sha <sha>] [--port 8787] [--base-url http://...]
 *
 * The output contract is deliberately the one the rest of the pipeline already
 * knows: `f_0001.png` … `f_####.png` at exactly PLATE_WIDTH x PLATE_HEIGHT, plus
 * `manifest.json` with the keys `03_encode_plate.sh` and `run.py` read.
 *
 * Chrome screenshots the *CSS* box at deviceScaleFactor SS, so SUPERSAMPLE=2
 * draws 2x the pixels without writing 4x the bytes to disk.
 */
import fs from "node:fs";
import fsp from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");

const SOFTWARE = /swiftshader|llvmpipe|software/i;

const CHROME_ARGS = [
  "--no-sandbox",
  "--enable-gpu",
  "--use-angle=gl-egl",
  "--ignore-gpu-blocklist",
  "--hide-scrollbars",
  "--disable-lcd-text",
  "--font-render-hinting=none",
];

// ---------------------------------------------------------------- arguments

function usage() {
  console.log(`usage: node scripts/three/render.mjs --scene <dir> --out <dir> [options]

  --scene <dir>        folder containing index.html + scene.js + timeline.json
  --out <dir>          output folder for f_####.png + manifest.json
  --first <n>          first frame number (default 1)
  --last <n>           last frame number, inclusive (default: from timeline)
  --fps <n>            frame rate (default 30)
  --width <px>         plate width (default 1080)
  --height <px>        plate height (default 1920)
  --supersample <n>    SSAA factor (default 1)
  --antialias <0|1>    MSAA on the composer target (default 1)
  --resume             continue only if the manifest matches; else exit 1
  --range A-B          archive + re-render A..B, mark the plate partial
  --dry-run            print the plan and exit without launching Chrome
  --scene-sha <sha>    use this scene hash instead of computing one
  --port <n>           server port (default 8787 / $PORT)
  --base-url <url>     full page URL, skips port/path resolution`);
}

function parseArgs(argv) {
  const out = {
    first: null,
    last: null,
    fps: 30,
    width: 1080,
    height: 1920,
    supersample: 1,
    antialias: 1,
    resume: false,
    range: null,
    dryRun: false,
    sceneSha: null,
    port: Number(process.env.PORT || 8787),
    baseUrl: null,
  };
  const need = (i, flag) => {
    if (i + 1 >= argv.length) {
      console.error(`ERROR: ${flag} needs a value.`);
      process.exit(2);
    }
    return argv[i + 1];
  };
  const num = (v, flag) => {
    const n = Number(v);
    if (!Number.isFinite(n)) {
      console.error(`ERROR: ${flag} expects a number, got ${v}`);
      process.exit(2);
    }
    return n;
  };

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    switch (a) {
      case "--scene": out.scene = need(i, a); i++; break;
      case "--out": out.out = need(i, a); i++; break;
      case "--first": out.first = num(need(i, a), a); i++; break;
      case "--last": out.last = num(need(i, a), a); i++; break;
      case "--fps": out.fps = num(need(i, a), a); i++; break;
      case "--width": out.width = num(need(i, a), a); i++; break;
      case "--height": out.height = num(need(i, a), a); i++; break;
      case "--supersample": out.supersample = num(need(i, a), a); i++; break;
      case "--antialias": out.antialias = num(need(i, a), a) ? 1 : 0; i++; break;
      case "--port": out.port = num(need(i, a), a); i++; break;
      case "--base-url": out.baseUrl = need(i, a); i++; break;
      case "--scene-sha": out.sceneSha = need(i, a); i++; break;
      case "--resume": out.resume = true; break;
      case "--dry-run": out.dryRun = true; break;
      case "--range": {
        const m = /^(\d+)-(\d+)$/.exec(need(i, a));
        if (!m) {
          console.error("ERROR: --range must look like A-B, e.g. 120-240.");
          process.exit(2);
        }
        out.range = [Number(m[1]), Number(m[2])];
        i++;
        break;
      }
      case "-h":
      case "--help":
        usage();
        process.exit(0);
      default:
        console.error(`ERROR: unknown argument: ${a}`);
        process.exit(2);
    }
  }
  if (!out.scene || !out.out) {
    console.error("ERROR: --scene and --out are required.");
    usage();
    process.exit(2);
  }
  if (out.range && out.resume) {
    console.error("ERROR: --range and --resume cannot be combined.");
    process.exit(2);
  }
  out.fps = Math.max(1, Math.round(out.fps));
  out.width = Math.max(1, Math.round(out.width));
  out.height = Math.max(1, Math.round(out.height));
  out.supersample = Math.max(1, Math.round(out.supersample));
  out.scene = path.resolve(ROOT, out.scene);
  out.out = path.resolve(ROOT, out.out);
  return out;
}

// ---------------------------------------------------------------- helpers

const nowIso = () => new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
const sha256 = (buf) => crypto.createHash("sha256").update(buf).digest("hex");
const framePath = (dir, n) => path.join(dir, `f_${String(n).padStart(4, "0")}.png`);
const exists = (p) => fs.existsSync(p) && fs.statSync(p).size > 0;

/**
 * A frame is only "already rendered" if it is a complete PNG of the plate size.
 *
 * Two failure modes were accepted silently before:
 *  - a truncated file, because `exists()` only asked for size > 0. A 400-byte
 *    fragment still carries a valid IHDR, so checking the header alone is not
 *    enough: the file must also end with the IEND chunk.
 *  - a frame from another plate size or anti-aliasing setting, which spliced
 *    two rasterisations into one plate.
 *
 * PNG layout: 8-byte signature, then length(4) + "IHDR"(4) + width(4)
 * height(4) big-endian. The final 12 bytes of a complete file are
 * length=0, "IEND", and a fixed CRC (ae 42 60 82).
 */
const PNG_SIG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const PNG_IEND = Buffer.from([0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4e, 0x44,
                              0xae, 0x42, 0x60, 0x82]);
const isPngOfSize = (p, w, h) => {
  let fd;
  try {
    fd = fs.openSync(p, "r");
    const size = fs.fstatSync(fd).size;
    if (size < 24 + PNG_IEND.length) return false;
    const head = Buffer.alloc(24);
    if (fs.readSync(fd, head, 0, 24, 0) < 24) return false;
    if (!head.subarray(0, 8).equals(PNG_SIG)) return false;
    if (head.toString("latin1", 12, 16) !== "IHDR") return false;
    if (head.readUInt32BE(16) !== w || head.readUInt32BE(20) !== h) return false;
    const tail = Buffer.alloc(PNG_IEND.length);
    fs.readSync(fd, tail, 0, PNG_IEND.length, size - PNG_IEND.length);
    return tail.equals(PNG_IEND);
  } catch {
    return false;
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
};

/**
 * Hash everything that can change a frame: the page, the loader, the shot
 * modules, the timing, and the model. Sorted, so a filesystem reorder cannot
 * change the hash.
 */
async function computeSceneSha(sceneDir) {
  const files = [];
  const walk = async (dir) => {
    for (const entry of await fsp.readdir(dir, { withFileTypes: true })) {
      const p = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        if (entry.name === "node_modules" || entry.name.startsWith(".")) continue;
        await walk(p);
      } else if (/\.(js|mjs|html|json)$/.test(entry.name)) {
        files.push(p);
      }
    }
  };
  await walk(sceneDir);

  // The GLB is named by parts.json, so it is not necessarily in the walk above.
  const partsPath = path.join(sceneDir, "parts.json");
  if (fs.existsSync(partsPath)) {
    try {
      const parts = JSON.parse(fs.readFileSync(partsPath, "utf8"));
      if (parts && typeof parts.glb === "string" && parts.glb.trim()) {
        const glb = path.resolve(sceneDir, parts.glb.trim());
        if (fs.existsSync(glb)) files.push(glb);
      }
    } catch {
      /* an unreadable parts.json is check_parts.py's problem, not ours */
    }
  }

  if (!files.length) return "";
  const lines = [];
  for (const f of [...new Set(files)].sort()) {
    lines.push(`${path.relative(sceneDir, f)}\0${sha256(await fsp.readFile(f))}`);
  }
  return sha256(lines.join("\n"));
}

function readTimeline(sceneDir) {
  const p = path.join(sceneDir, "timeline.json");
  if (!fs.existsSync(p)) return null;
  try {
    return JSON.parse(fs.readFileSync(p, "utf8"));
  } catch {
    return null;
  }
}

function nextArchiveDir(outDir) {
  const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
  const root = `${outDir}.old`;
  let dest = path.join(root, stamp);
  let n = 1;
  while (fs.existsSync(dest)) dest = path.join(root, `${stamp}-${n++}`);
  return dest;
}

async function archiveRange(outDir, a, b) {
  const dest = nextArchiveDir(outDir);
  let moved = 0;
  for (const entry of await fsp.readdir(outDir).catch(() => [])) {
    const m = /^f_(\d+)\.png$/.exec(entry);
    if (!m) continue;
    const n = Number(m[1]);
    if (n < a || n > b) continue;
    await fsp.mkdir(dest, { recursive: true });
    await fsp.rename(path.join(outDir, entry), path.join(dest, entry));
    moved++;
  }
  if (moved) console.log(`→ ${moved} previous frame(s) archived to ${dest}/`);
  return { dest, moved };
}

/** Write JSON to a temp file then rename, so a crash never leaves half a file. */
async function writeManifest(outDir, data) {
  const target = path.join(outDir, "manifest.json");
  const tmp = path.join(outDir, `.manifest.json.tmp.${process.pid}`);
  await fsp.writeFile(tmp, JSON.stringify(data, null, 2) + "\n", "utf8");
  await fsp.rename(tmp, target);
  return target;
}

function pageUrl(sceneDir, port) {
  const rel = path.relative(ROOT, sceneDir);
  if (rel.startsWith("..")) {
    console.error(`ERROR: --scene must live inside the repo (root = ${ROOT}), got ${sceneDir}`);
    process.exit(2);
  }
  const urlPath = rel.split(path.sep).map(encodeURIComponent).join("/");
  return `http://127.0.0.1:${port}/${urlPath}/index.html`;
}

function fmtBytes(n) {
  if (n >= 1e9) return `${(n / 1e9).toFixed(2)} GB`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} MB`;
  return `${(n / 1e3).toFixed(0)} kB`;
}

// ---------------------------------------------------------------- main

const args = parseArgs(process.argv.slice(2));
const { scene: SCENE_DIR, out: OUT_DIR, width: W, height: H, supersample: SS } = args;
const CSS_W = W / SS;
const CSS_H = H / SS;

if (!fs.existsSync(path.join(SCENE_DIR, "index.html"))) {
  console.error(`ERROR: ${path.join(SCENE_DIR, "index.html")} is missing.`);
  process.exit(1);
}

const timeline = readTimeline(SCENE_DIR);
if (!timeline || !Number.isFinite(Number(timeline.total))) {
  console.error(`ERROR: ${path.join(SCENE_DIR, "timeline.json")} is missing or has no numeric total.`);
  console.error("       Stage 1/3 writes it (three_timeline.py) before a render can start.");
  process.exit(1);
}

const FPS = args.fps;
const FIRST = Math.round(args.first ?? 1);
// Last frame comes from the timeline: total seconds * fps, plus the guard frame.
// The plan's contract is FRAMES video frames + 1 guard, so total*fps rounds to
// the video count and the guard is one after it.
const VIDEO_LAST = Math.round(Number(timeline.total) * FPS);
const LAST = Math.round(args.last ?? (VIDEO_LAST + 1));
const FRAMES = LAST - FIRST + 1;
if (FRAMES <= 0) {
  console.error(`ERROR: empty frame range (${FIRST}–${LAST}).`);
  process.exit(2);
}

/**
 * The guard frame is the seam frame one past the video, rendered from t=0.
 * It is only part of THIS render when the range starts at frame 1 and runs to
 * VIDEO_LAST + 1. A 30–39 fixture has no guard, so the manifest must not call
 * frame 39 one: `guard_frame: LAST` used to label any overridden --last as the
 * guard, which reads as a verified seam that was never rendered.
 * Consumers (`qa_frames`, `check_loop`) derive the guard from FRAMES, so this
 * field is descriptive only.
 */
const GUARD = (FIRST === 1 && LAST === VIDEO_LAST + 1) ? LAST : null;
const VIDEO_FRAMES = GUARD === null ? FRAMES : FRAMES - 1;

/**
 * Frame number -> absolute seconds.
 *
 * Frames 1..N are the film: frame 1 is t=0, frame N is the last video frame.
 * The guard frame (N+1) is rendered from t=0 as well, so it is identical to
 * frame 1 *by construction* (plan §3.1) instead of relying on the authoring to
 * land p=1 of the last shot on p=0 of the first. Rendering it at (N+1-1)/FPS
 * put it a whole frame past the end, which is a different pose, not the seam.
 */
function frameTime(frame) {
  if (frame === LAST && LAST > VIDEO_LAST) return 0;
  return (frame - 1) / FPS;
}

const sceneSha = args.sceneSha || (await computeSceneSha(SCENE_DIR));
const url = args.baseUrl || pageUrl(SCENE_DIR, args.port);
// The page owns its own sizing; a bare URL would fall back to 1080x1920 and the
// screenshot would clip a corner of a larger render. Always pass the plan.
function withQuery(base, params) {
  const q = new URLSearchParams(params);
  return `${base}${base.includes("?") ? "&" : "?"}${q}`;
}
const pageHref = withQuery(url, { w: W, h: H, ss: SS, aa: args.antialias, fps: FPS });
const manifestPath = path.join(OUT_DIR, "manifest.json");
const chrome = process.env.CHROME || "/usr/bin/google-chrome";

// ------------------------------ resume: decide before launching Chrome
let renderFrames = [];
for (let n = FIRST; n <= LAST; n++) renderFrames.push(n);

let mode = "full";
let partial = false;
let ranges = [];
let resumeStartedAt = null;

if (args.resume) {
  mode = "resume";
  if (!fs.existsSync(manifestPath)) {
    console.error(`ERROR: --resume: no manifest at ${manifestPath}.`);
    console.error("       Cannot confirm the existing frames match; do a full render.");
    process.exit(1);
  }
  let prev;
  try {
    prev = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  } catch (e) {
    console.error(`ERROR: --resume: manifest is not valid JSON (${e.message}).`);
    process.exit(1);
  }
  const problems = [];
  if (prev.scene_sha256 !== sceneSha) {
    problems.push(`scene changed (${String(prev.scene_sha256).slice(0, 12)} → ${sceneSha.slice(0, 12)})`);
  }
  if (Number(prev.frames) !== FRAMES) problems.push(`frames ${prev.frames} ≠ ${FRAMES}`);
  if (Number(prev.fps) !== FPS) problems.push(`fps ${prev.fps} ≠ ${FPS}`);
  if (Number(prev.samples) !== SS) problems.push(`samples ${prev.samples} ≠ ${SS}`);
  // Geometry and anti-aliasing change the pixels without changing the frame
  // count, so a plate rendered at another size would otherwise be "resumed"
  // and encoded as a mix of two rasterisations.
  if (prev.width !== undefined && Number(prev.width) !== W) {
    problems.push(`width ${prev.width} ≠ ${W}`);
  }
  if (prev.height !== undefined && Number(prev.height) !== H) {
    problems.push(`height ${prev.height} ≠ ${H}`);
  }
  if (prev.antialias !== undefined && Number(prev.antialias) !== args.antialias) {
    problems.push(`antialias ${prev.antialias} ≠ ${args.antialias}`);
  }
  if (prev.first !== undefined && Number(prev.first) !== FIRST) {
    problems.push(`first ${prev.first} ≠ ${FIRST}`);
  }
  if (prev.last !== undefined && Number(prev.last) !== LAST) {
    problems.push(`last ${prev.last} ≠ ${LAST}`);
  }
  if (prev.partial === true) problems.push("manifest marks the plate partial");
  if (problems.length) {
    console.error(`ERROR: --resume cannot continue: ${problems.join("; ")}.`);
    console.error("       The shell script should archive the old frames and do a full render.");
    process.exit(1);
  }
  // A frame counts as present only if it is a non-empty PNG of the plate size.
  // A 400-byte truncated file used to satisfy `exists()`, and the encoder would
  // then fail on it much later; a frame from another plate size used to be
  // accepted silently.
  const rejected = [];
  renderFrames = renderFrames.filter((n) => {
    const p = framePath(OUT_DIR, n);
    if (!exists(p)) return true;
    if (!isPngOfSize(p, W, H)) {
      rejected.push(n);
      return true;
    }
    return false;
  });
  if (rejected.length) {
    console.log(`→ resume: ${rejected.length} frame(s) are not ${W}×${H} PNGs and will be re-rendered ` +
      `(${rejected.slice(0, 5).join(", ")}${rejected.length > 5 ? ", …" : ""})`);
  }
  resumeStartedAt = prev.started_at || null;
  if (renderFrames.length === 0) {
    console.log(`✅ resume: all ${FRAMES} frames exist and the manifest matches. Nothing rendered.`);
    process.exit(0);
  }
  console.log(`→ resume: ${renderFrames.length}/${FRAMES} frame(s) missing — ${renderFrames[0]}…${renderFrames[renderFrames.length - 1]}`);
}

if (args.range) {
  mode = "range";
  const [a, b] = args.range;
  // `partial` means "this plate mixes frames from two different scenes", so a
  // later --resume must not trust it and the encoder must not run. A repair of
  // a few frames of the SAME scene is not that: the scene hash, frame count,
  // fps and samples still match the existing manifest, so the rest of the
  // plate is valid and only the window is new. Marking a same-scene repair
  // partial made the plate permanently unencodable (run.py refuses
  // partial=true) and forced a 414 s full re-render to fix one frame.
  let prev = null;
  try {
    prev = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  } catch {
    prev = null;
  }
  const sameScene =
    prev !== null &&
    prev.scene_sha256 === sceneSha &&
    Number(prev.frames) === FRAMES &&
    Number(prev.fps) === FPS &&
    Number(prev.samples) === SS;
  partial = !sameScene;
  ranges = [[a, b]];
  if (!sameScene) {
    console.log(
      "→ range: no matching manifest for this scene — marking the plate partial " +
      "(mixed scenes); a full render is required before encoding.",
    );
  }
  if (a < FIRST || b > LAST) {
    console.warn(`⚠️  range ${a}–${b} is outside the scene range ${FIRST}–${LAST}.`);
  }
  // Only the requested window is rendered; everything else stays as it was.
  renderFrames = renderFrames.filter((n) => n >= a && n <= b);
  if (renderFrames.length === 0) {
    console.error(`ERROR: range ${a}–${b} has no frames inside ${FIRST}–${LAST}.`);
    process.exit(2);
  }
}

// ---------------------------------------------------------------- dry run
if (args.dryRun) {
  const bytes = FRAMES * W * H * 3;
  console.log(`plan: ${mode}`);
  console.log(`  page        ${pageHref}`);
  console.log(`  scene       ${SCENE_DIR}`);
  console.log(`  out         ${OUT_DIR}`);
  console.log(`  frames      ${FRAMES} (${FIRST}–${LAST}), ${FPS} fps, guard ${LAST}`);
  console.log(`  plate       ${W}×${H}  (css ${CSS_W}×${CSS_H}, supersample ${SS}, antialias ${args.antialias})`);
  console.log(`  disk        ~${fmtBytes(bytes)} raw (${bytes} bytes: frames × W × H × 3)`);
  console.log(`  scene sha   ${sceneSha || "(none)"}`);
  if (mode === "range") {
    console.log(`  archive     ${OUT_DIR}.old/<utc>/ for frames ${ranges[0][0]}–${ranges[0][1]}`);
  }
  console.log(`  manifest    ${manifestPath}`);
  console.log(`    scene_sha256, frames=${FRAMES}, video_frames=${VIDEO_FRAMES}, guard_frame=${GUARD}, fps=${FPS},`);
  console.log(`    samples=${SS}, antialias=${args.antialias}, first=${FIRST}, last=${LAST}, renderer="three",`);
  console.log(`    three, chrome, gpu, mode="${mode}", partial=${partial}, ranges=${JSON.stringify(ranges)},`);
  console.log("    started_at, finished_at, width, height");
  process.exit(0);
}

// ---------------------------------------------------------------- files
await fsp.mkdir(OUT_DIR, { recursive: true });
if (mode === "range") await archiveRange(OUT_DIR, ranges[0][0], ranges[0][1]);

// ---------------------------------------------------------------- browser
const startedAt = nowIso();

const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: [
    ...CHROME_ARGS,
    `--force-device-scale-factor=${SS}`,
  ],
});

let exitCode = 0;
let gpu = "unknown";
let threeRev = "unknown";

try {
  const page = await browser.newPage();
  await page.setViewport({ width: Math.round(CSS_W), height: Math.round(CSS_H), deviceScaleFactor: SS });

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
    // These two are optional by design: parts.json is absent until stage 3
    // authors a GLB, and the browser always asks for a favicon.
    if (/\/(parts\.json|favicon\.ico)$/.test(p)) return;
    console.error(`HTTP ${res.status()} ${p}`);
    pageErrors.push(`HTTP ${res.status()} ${p}`);
  });

  await page.goto(pageHref, { waitUntil: "load", timeout: 60000 });

  try {
    await page.waitForFunction("window.__ready === true || window.__error !== null", { timeout: 90000 });
  } catch {
    const err = await page.evaluate(() => window.__error).catch(() => null);
    console.error("ERROR: timeout waiting for window.__ready (90 s).");
    if (err) console.error(`window.__error: ${err}`);
    console.error(`Check that ${url} is served by scripts/three/server.mjs.`);
    throw new Error("page never became ready");
  }

  const initError = await page.evaluate(() => window.__error);
  if (initError) throw new Error(`page init failed: ${initError}`);
  if (pageErrors.length) throw new Error(`page error: ${pageErrors[0]}`);

  const meta = await page.evaluate(() => window.__meta);
  threeRev = String(meta?.three ?? "unknown");

  gpu = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2");
    if (!gl) return "no-webgl2";
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
  });
  if (SOFTWARE.test(gpu)) {
    throw new Error(`software renderer (${gpu}) — run scripts/three/probe.mjs and fix the GPU first`);
  }

  console.log(`→ ${mode}: ${renderFrames.length} frame(s) at ${W}×${H} (ss=${SS}, aa=${args.antialias}), ${FPS} fps`);
  console.log(`   ${gpu}`);

  const clip = { x: 0, y: 0, width: CSS_W, height: CSS_H };
  const t0 = Date.now();
  let done = 0;

  for (const frame of renderFrames) {
    const t = frameTime(frame);
    const landed = await page.evaluate((tt) => window.renderAt(tt), t);
    if (!landed || typeof landed.shot !== "string") throw new Error(`renderAt(${t}) returned nothing at frame ${frame}`);

    await page.screenshot({
      path: framePath(OUT_DIR, frame),
      type: "png",
      clip,
      captureBeyondViewport: false,
    });

    done++;
    if (done === 1 || done % 30 === 0 || done === renderFrames.length) {
      const elapsed = (Date.now() - t0) / 1000;
      const rate = done / Math.max(elapsed, 1e-3);
      const eta = (renderFrames.length - done) / Math.max(rate, 1e-3);
      console.log(`   f_${String(frame).padStart(4, "0")}  ${done}/${renderFrames.length}  ${rate.toFixed(2)} fps  eta ${Math.round(eta)}s`);
    }
  }

  if (pageErrors.length) throw new Error(`page error: ${pageErrors[0]}`);

  const seconds = (Date.now() - t0) / 1000;
  console.log(`done ${renderFrames.length} frames in ${seconds.toFixed(1)}s`);

  const manifest = {
    scene_sha256: sceneSha,
    frames: FRAMES,
    video_frames: VIDEO_FRAMES,
    guard_frame: GUARD,
    fps: FPS,
    samples: SS,
    antialias: args.antialias,
    first: FIRST,
    last: LAST,
    renderer: "three",
    three: threeRev,
    chrome: await browser.version(),
    gpu,
    mode,
    partial,
    ranges,
    started_at: resumeStartedAt || startedAt,
    finished_at: nowIso(),
    width: W,
    height: H,
  };
  const written = await writeManifest(OUT_DIR, manifest);
  console.log(`→ manifest: ${written}`);
} catch (e) {
  console.error(`ERROR: ${e.message}`);
  exitCode = 1;
} finally {
  await browser.close().catch(() => {});
}

process.exit(exitCode);
