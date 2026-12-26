import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// Writes sw.js with every app file listed, so the app opens without a network.
function serviceWorker(): Plugin {
  let out = "";
  return {
    name: "service-worker",
    apply: "build",
    configResolved(c) {
      if (!c.build.ssr) out = resolve(c.root, c.build.outDir);
    },
    closeBundle() {
      const list = (dir: string) =>
        readdirSync(resolve(out, dir)).sort().map((f) => `/${dir}/${f}`);
      const files = ["/", "/trueovr.svg", "/manifest.webmanifest", ...list("assets"), ...list("fonts")];
      const source = readFileSync(resolve(import.meta.dirname, "src/pwa/sw.js"), "utf8");
      const hash = createHash("sha256").update(source);
      for (const f of files)
        hash.update(f).update(readFileSync(resolve(out, f === "/" ? "index.html" : f.slice(1))));
      writeFileSync(
        resolve(out, "sw.js"),
        source
          .replace("__VERSION__", hash.digest("hex").slice(0, 10))
          .replace("__FILES__", JSON.stringify(files)),
      );
    },
  };
}
export default defineConfig({ plugins: [react(), serviceWorker()] });
