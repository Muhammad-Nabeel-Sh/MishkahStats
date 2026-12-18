// Serves the Learn portal (website/learn, built by scripts/build_learn.py) at /learn/ in the dev
// server and copies it into the build, so the app can show the course, labs and tutorials offline.
import fs from "node:fs";
import path from "node:path";
import type { Plugin } from "vite";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
  ".txt": "text/plain; charset=utf-8",
};

export function learnPortal(dir: string): Plugin {
  let outDir = "dist";
  return {
    name: "learn-portal",
    configResolved(cfg) {
      outDir = path.resolve(cfg.root, cfg.build.outDir);
    },
    configureServer(server) {
      server.middlewares.use("/learn", (req, res, next) => {
        const url = decodeURIComponent((req.url ?? "/").split(/[?#]/)[0]);
        let file = path.normalize(path.join(dir, url));
        if (!file.startsWith(dir)) return next();
        if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
        if (!fs.existsSync(file)) return next();
        res.setHeader("Content-Type", TYPES[path.extname(file)] ?? "application/octet-stream");
        fs.createReadStream(file).pipe(res);
      });
    },
    closeBundle() {
      if (!fs.existsSync(dir)) {
        throw new Error(`Learn portal not found at ${dir}; run: python scripts/build_learn.py`);
      }
      fs.cpSync(dir, path.join(outDir, "learn"), { recursive: true });
    },
  };
}
