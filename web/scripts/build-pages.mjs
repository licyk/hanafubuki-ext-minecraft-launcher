// Build every page once: stamp `data-page` into the entry, run Vite for it,
// and put the entry back, so all pages share one `index.html`.
import { readFileSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
const entry = join(root, "index.html");
const original = readFileSync(entry, "utf8");
const PAGES = ["launcher", "overview", "settings", "mods", "export", "prompt"];

try {
  for (const page of PAGES) {
    const depth = page === "launcher" ? "" : "../";
    writeFileSync(
      entry,
      original.replaceAll("%PAGE%", page).replaceAll("__HANAFUBUKI__", depth + "__hanafubuki"),
      "utf8",
    );
    execFileSync(process.execPath, [join(root, "node_modules/vite/bin/vite.js"), "build", "--mode", page], {
      cwd: root,
      stdio: "inherit",
    });
  }
} finally {
  writeFileSync(entry, original, "utf8");
}
