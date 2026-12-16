import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import test from "node:test";

const cwd = fileURLToPath(new URL("../", import.meta.url));
const python = ["python3", "python"].find(bin =>
  spawnSync(bin, ["-c", "import sys; sys.exit(sys.version_info < (3, 10))"], {cwd}).status === 0);

test("SQLite fixture exports committed, scoped effects to receipt-summary", {
  skip: python ? false : "SQLite example requires Python 3.10+",
}, () => {
  const cases = [
    ["replay", [["1", true], ["1", true]], true, "yes", "yes"],
    ["duplicate", [["1", true], ["2", true]], true, "no", "yes"],
    ["partial", [["1", true]], undefined, "unknown", "yes"],
    ["wrong-version", [["1", true], ["2", false]], true, "no", "yes"],
  ];
  for (const [fixture, effects, complete, exactlyOnce, atLeastOnce] of cases) {
    const exported = spawnSync(python, ["examples/receiver-sqlite.py", fixture], {cwd, encoding: "utf8"});
    assert.equal(exported.status, 0, exported.stderr);
    const envelope = JSON.parse(exported.stdout);
    assert.equal(envelope.complete, complete, fixture);
    assert.deepEqual(envelope.effects, effects.map(([effectId, matches]) => ({
      authority: "demo-sqlite-receiver", effectId, matches,
    })), fixture);

    const verdict = spawnSync(process.execPath, ["cli.mjs", "receipt-summary", "-"], {
      cwd, encoding: "utf8", input: exported.stdout,
    });
    assert.equal(verdict.status, 0, verdict.stderr);
    assert.deepEqual(JSON.parse(verdict.stdout), {exactlyOnce, atLeastOnce}, fixture);
  }
});
