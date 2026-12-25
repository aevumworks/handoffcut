// One self-contained document for both GitHub Pages and offline use.
import {readFileSync, mkdirSync, writeFileSync} from "node:fs";
const read = name => readFileSync(new URL(name, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const samples = Object.fromEntries(["receipt-once", "receipt-at-least", "cross", "pocketflow", "release", "formats", "missing"]
  .map(k => [k, JSON.parse(read("examples/" + k + ".json"))]));
const chart = Object.values(JSON.parse(read("study/ceilings.json")).views);
const code = "const samples = " + JSON.stringify(samples).replaceAll("<", "\\u003c") +
  ";\nconst results = " + JSON.stringify(chart.map(r => r.exactPairCeiling)) + ";";
const html = read("web/page.html")
  .replace("/* style */", () => read("web/style.css"))
  .replace("/* core */", () => read("core.mjs"))
  .replace("/* samples */", () => code)
  .replace("/* application */", () => read("web/app.js"));
const target = new URL("docs/index.html", import.meta.url);
if (process.argv.length === 3 && process.argv[2] === "--check") {
  // Do not repair a stale bundle in the validation path.
  let actual;
  try { actual = readFileSync(target); }
  catch (error) { if (error.code !== "ENOENT") throw error; }
  if (!actual?.equals(Buffer.from(html, "utf8"))) {
    console.error("STALE_BUNDLE: run npm run build and review docs/index.html");
    process.exitCode = 1;
  }
} else if (process.argv.length === 2) {
  mkdirSync(new URL("./docs/", import.meta.url), {recursive: true});
  writeFileSync(target, html);
} else {
  console.error("usage: node build.mjs [--check]");
  process.exitCode = 2;
}
