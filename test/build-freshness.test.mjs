import assert from "node:assert/strict";
import {cpSync, mkdtempSync, readFileSync, writeFileSync, rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {fileURLToPath} from "node:url";
import {spawnSync} from "node:child_process";
import test from "node:test";

const repo=fileURLToPath(new URL("../",import.meta.url));

test("check exact generated page without changing stale or missing output", () => {
  const root=mkdtempSync(join(tmpdir(),"handoffcut-build-"));
  try {
    for (const name of ["build.mjs","core.mjs","web","examples","study","docs"])
      cpSync(join(repo,name),join(root,name),{recursive:true});
    const page=join(root,"docs/index.html");
    const source=join(root,"web/page.html");
    const run=(...args)=>spawnSync(process.execPath,["build.mjs",...args],{cwd:root,encoding:"utf8"});
    const approved=readFileSync(page);
    assert.equal(run("--check").status,0);
    const mut=readFileSync(source,"utf8").replace("Agent memory lab","Agent memory lab control");
    assert.notEqual(mut,readFileSync(source,"utf8"));
    writeFileSync(source,mut);
    const stale=run("--check");
    assert.equal(stale.status,1);
    assert.match(stale.stderr,/STALE_BUNDLE/);
    assert.deepEqual(readFileSync(page),approved);
    assert.equal(run().status,0);
    assert.equal(run("--check").status,0);
    assert.notDeepEqual(readFileSync(page),approved);
    rmSync(page);
    assert.equal(run("--check").status,1);
    assert.throws(()=>readFileSync(page),{code:"ENOENT"});
  } finally {rmSync(root,{recursive:true,force:true});}
});
