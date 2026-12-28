import test from "node:test";
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {displayName,filenameToken,encodeFilenameRoster} from "../filename-identity-receipt.mjs";
import {displayDigest,nativeReplay} from "../examples/node-filename-identity-replay.mjs";

test("canonical UTF8 display on every two-byte input and UTF8 boundary controls",()=>{
  const code=`import hashlib
from filename_identity_receipt import display_name
h=hashlib.sha256()
def add(raw):
    text=display_name(raw).encode("utf-8")
    h.update(len(text).to_bytes(4,"big"));h.update(text)
for x in range(256):
    for y in range(256):add(bytes([x,y]))
for b in ("efbbbf","f09f9880","f48fbfbf","f4908080","eda080","e08080","c0af","e282","f09f98","e2c2a9","e282ac","f09f9880efbbbf"):add(bytes.fromhex(b))
print(h.hexdigest())`;
  const py=spawnSync(process.env.PYTHON||"python",["-S","-B","-c",code],{encoding:"utf8",timeout:20000});
  assert.equal(py.status,0,py.stderr);
  assert.equal(displayDigest(),py.stdout.trim());
});
test("strict tokens keep distinct invalid bytes and literal escape spellings",()=>{
  const a=Buffer.from("636166e92e706466","hex"),b=Buffer.from("caf\\udce9.pdf");
  assert.equal(displayName(a),displayName(b));assert.notEqual(filenameToken(a),filenameToken(b));
  assert.equal(JSON.parse(encodeFilenameRoster([a,b])).entries.length,2);
  for(const value of ["",".","..","a/b","\0"])assert.throws(()=>filenameToken(Buffer.from(value)));
  assert.throws(()=>encodeFilenameRoster([a,a]));
});
test("native Node string labels read the wrong fixture, byte identities cross Python",
     {skip:process.platform==="win32"},()=>{
  const r=nativeReplay();assert.equal(r.native_entries,3);assert.equal(r.distinct_default_labels,1);
  assert.deepEqual(r.default_read_markers,["2","2","2"]);
  assert.deepEqual(r.exact_read_markers,["0","1","2"]);
  assert.equal(r.python_receiver_matches,true);
});
