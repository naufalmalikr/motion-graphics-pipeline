/**
 * Preflight GPU probe.
 *
 * SwiftShader / llvmpipe means Chrome lost the GPU and will render 10–50x slower.
 * That must fail hard *before* a 1800-frame render starts, not be discovered an
 * hour later. Exit 0 only when WebGL2 is present and the renderer is a real GPU.
 *
 * Usage:
 *   node scripts/three/probe.mjs [--chrome /path/to/chrome]
 *
 * Environment:
 *   CHROME  Chrome executable (default /usr/bin/google-chrome)
 */
import puppeteer from "puppeteer-core";

const SOFTWARE = /swiftshader|llvmpipe|software/i;

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--chrome") out.chrome = argv[++i];
    else if (a.startsWith("--chrome=")) out.chrome = a.slice(9);
    else if (a === "-h" || a === "--help") {
      console.log("usage: node scripts/three/probe.mjs [--chrome <path>]");
      process.exit(0);
    } else {
      console.error(`unknown argument: ${a}`);
      process.exit(2);
    }
  }
  return out;
}

const args = parseArgs(process.argv.slice(2));
const chrome = args.chrome || process.env.CHROME || "/usr/bin/google-chrome";

const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: [
    "--no-sandbox",
    "--enable-gpu",
    "--use-angle=gl-egl",
    "--ignore-gpu-blocklist",
    "--hide-scrollbars",
    "--disable-lcd-text",
    "--font-render-hinting=none",
  ],
});

let info;
try {
  const page = await browser.newPage();
  await page.goto("about:blank");
  info = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2");
    if (!gl) return { webgl2: false };
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    return {
      webgl2: true,
      renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
      vendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
    };
  });
} finally {
  await browser.close();
}

if (!info.webgl2) {
  console.error("webgl2: missing");
  console.error("FAIL: Chrome has no WebGL2 context. The plate renderer cannot run.");
  process.exit(1);
}

console.log(`renderer: ${info.renderer}`);
if (info.vendor) console.log(`vendor: ${info.vendor}`);
console.log("webgl2: ok");

if (SOFTWARE.test(info.renderer)) {
  console.error(`FAIL: software renderer (${info.renderer}).`);
  console.error("Refusing to render on SwiftShader/llvmpipe — check the GPU driver and --use-angle=gl-egl.");
  process.exit(1);
}
