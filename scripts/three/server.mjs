/**
 * Static server for the plate renderer.
 *
 * Root is the repository, so importmap paths like `/node_modules/three/...`
 * and `/scripts/three/...` resolve regardless of how deep a production page
 * lives. That is why the page uses absolute importmap paths.
 *
 * Usage:
 *   node scripts/three/server.mjs [--port 8787]
 *   node scripts/three/server.mjs --check [--port 8787]   # exit 0 if it answers
 */
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".glb": "model/gltf-binary",
  ".gltf": "model/gltf+json",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".hdr": "application/octet-stream",
  ".woff2": "font/woff2",
  ".ttf": "font/ttf",
  ".wasm": "application/wasm",
};

function parseArgs(argv) {
  const out = { port: Number(process.env.PORT || 8787), check: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--check") out.check = true;
    else if (a === "--port") out.port = Number(argv[++i]);
    else if (a.startsWith("--port=")) out.port = Number(a.slice(7));
    else if (a === "-h" || a === "--help") {
      console.log("usage: node scripts/three/server.mjs [--port 8787] [--check]");
      process.exit(0);
    } else {
      console.error(`unknown argument: ${a}`);
      process.exit(2);
    }
  }
  if (!Number.isInteger(out.port) || out.port <= 0) {
    console.error(`invalid port: ${out.port}`);
    process.exit(2);
  }
  return out;
}

const { port, check } = parseArgs(process.argv.slice(2));

/** --check: is a server already listening and serving this repo? */
if (check) {
  const req = http.get({ host: "127.0.0.1", port, path: "/scripts/three/index.html", timeout: 1500 }, (res) => {
    res.resume();
    process.exit(res.statusCode === 200 ? 0 : 1);
  });
  req.on("timeout", () => {
    req.destroy();
    process.exit(1);
  });
  req.on("error", () => process.exit(1));
} else {
  const server = http.createServer((req, res) => {
    let urlPath;
    try {
      urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
    } catch {
      res.writeHead(400).end("bad request");
      return;
    }

    // Resolve against the root and then verify containment. `path.join` alone
    // lets `../` escape, and a prefix check on the joined string would accept
    // `/root-evil`. Resolve first, then require the separator.
    let file = path.resolve(ROOT, "." + path.posix.normalize(urlPath));
    if (file !== ROOT && !file.startsWith(ROOT + path.sep)) {
      res.writeHead(403).end("forbidden");
      return;
    }
    if (urlPath.endsWith("/")) file = path.join(file, "index.html");

    fs.stat(file, (err, stat) => {
      if (err || !stat.isFile()) {
        res.writeHead(404, { "content-type": "text/plain; charset=utf-8" }).end("not found");
        return;
      }
      fs.readFile(file, (readErr, data) => {
        if (readErr) {
          res.writeHead(500, { "content-type": "text/plain; charset=utf-8" }).end("read error");
          return;
        }
        res.writeHead(200, {
          "content-type": TYPES[path.extname(file).toLowerCase()] || "application/octet-stream",
          "content-length": data.length,
          // Every render must read the freshly edited scene.js, never a cache.
          "cache-control": "no-store",
          "access-control-allow-origin": "*",
        });
        res.end(data);
      });
    });
  });

  server.on("error", (err) => {
    console.error(`server error on port ${port}: ${err.message}`);
    process.exit(1);
  });

  server.listen(port, "127.0.0.1", () => {
    console.log(`serving ${ROOT} on http://127.0.0.1:${port}`);
  });
}
