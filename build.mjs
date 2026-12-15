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
mkdirSync(new URL("./docs/", import.meta.url), {recursive: true});
writeFileSync(new URL("docs/index.html", import.meta.url), html);
