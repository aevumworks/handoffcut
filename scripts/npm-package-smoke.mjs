// Reproducible local package qualification. Never publishes or fetches packages.
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,copyFileSync,rmSync,existsSync} from "node:fs";
import {tmpdir} from "node:os";
import {join,dirname} from "node:path";
import {fileURLToPath} from "node:url";

const root=fileURLToPath(new URL("../",import.meta.url));
const npmCli=process.env.npm_execpath;
if(!npmCli)throw new Error("Run with npm run test:package");
const expected=[
  "LICENSE","NPM-LOCAL-PACKAGE.md","README.md","README.zh-CN.md","bounded-text-preview.mjs","choice-receipt.mjs",
  "cli.mjs","core.mjs","delivery-gate.mjs","examples/cross.json","examples/release.json",
  "examples/seen.json","json-dag-budget.mjs","json-reference-tree-receipt.mjs","package.json",
  "stream-settlement-gate.mjs","study/README.md","study/receipt-summary/README.md","study/receipt-summary/export.mjs",
  "study/receipt-summary/summary.mjs","wire-chat-text.mjs"
].sort();

const work=mkdtempSync(join(tmpdir(),"handoff-package-"));
const cache=join(work,"cache");
const env={...process.env,npm_config_cache:cache,npm_config_offline:"true",npm_config_ignore_scripts:"true",npm_config_audit:"false",npm_config_fund:"false"};
function invoke(args,cwd,status=0,input){
  const r=spawnSync(process.execPath,args,{cwd,env,encoding:"utf8",input,timeout:60000});
  if(r.error)throw r.error;
  assert.equal(r.status,status,r.stderr || r.stdout);
  return r.stdout;
}
const npm=(args,cwd,status=0,input)=>invoke([npmCli,...args],cwd,status,input);
function pack(source,out){
  mkdirSync(out);
  const [report]=JSON.parse(npm(["pack","--json","--ignore-scripts","--pack-destination",out],source));
  assert.deepEqual(report.files.map(x=>x.path).sort(),expected);
  return {report,tar:join(out,report.filename)};
}
try {
  const actual=pack(root,join(work,"actual"));
  // The mirror contains independently selected members and an unrelated
  // synthetic file. It must not enter the package even if present locally.
  const mirror=join(work,"mirror");mkdirSync(mirror);
  for(const name of expected){
    const dest=join(mirror,name);mkdirSync(dirname(dest),{recursive:true});
    copyFileSync(join(root,name),dest);
  }
  writeFileSync(join(mirror,"developer-local-marker.txt"),"synthetic local-only note");
  const withMarker=pack(mirror,join(work,"with-marker"));
  assert.equal(actual.report.entryCount,withMarker.report.entryCount);
  const consumer=join(work,"consumer");mkdirSync(consumer);
  writeFileSync(join(consumer,"package.json"),JSON.stringify({
    name:"handoffcut-offline-consumer",private:true,type:"module",scripts:{fixture:"handoffcut"}
  }));
  npm(["install","--offline","--ignore-scripts","--no-audit","--no-fund","--no-package-lock",actual.tar],consumer);
  const installed=join(consumer,"node_modules","handoffcut");
  assert.ok(!existsSync(join(installed,"developer-local-marker.txt")));
  const run=(args,status=0,input)=>npm(["run","--silent","fixture","--",...args],consumer,status,input);
  const example=name=>join(installed,"examples",name+".json");
  assert.match(run(["--help"]),/HandoffCut 0.1.0/);
  assert.equal(JSON.parse(run(["ceiling",example("cross")],1)).optimum,1);
  assert.equal(JSON.parse(run(["ceiling",example("cross"),"paused"])).optimum,2);
  assert.ok(JSON.parse(run(["audit",example("cross")],1)).conflicts>0);
  const plan=join(consumer,"plan.json");
  writeFileSync(plan,run(["compile",example("release")]));
  assert.equal(JSON.parse(run(["resume",plan,example("seen")])).status,"ready");
  const approved={authority:"receiver-demo",operation:"op-demo",target:"target-demo",payloadSha256:"a".repeat(64)};
  const receipt={operation:approved.operation,complete:true,effects:[{...approved,effectId:"e1"}]};
  const a=join(consumer,"approved.json"),r=join(consumer,"receipt.json");
  writeFileSync(a,JSON.stringify(approved));writeFileSync(r,JSON.stringify(receipt));
  assert.equal(JSON.parse(run(["delivery-gate",a,r])).exactlyOnce,"yes");
  const summaryPath=join(consumer,"summary.json");
  writeFileSync(summaryPath,JSON.stringify({complete:true,effects:[{authority:approved.authority,effectId:"e1",matches:true}]}));
  assert.equal(JSON.parse(run(["receipt-summary",summaryPath])).exactlyOnce,"yes");
  const stream={operation:approved.operation,requestSha256:"b".repeat(64),expectedChoices:1};
  const observed={operation:stream.operation,requestSha256:stream.requestSha256,lifecycle:"iteration_returned",events:[{index:0,finish_reason:"stop"}]};
  const sc=join(consumer,"stream-contract.json"),so=join(consumer,"stream.json");
  writeFileSync(sc,JSON.stringify({stream,receiver:approved}));writeFileSync(so,JSON.stringify(observed));
  assert.equal(JSON.parse(run(["stream-settlement-gate",sc,so,r])).matched,true);
  const sse=join(consumer,"body.sse");
  writeFileSync(sse,"data: "+JSON.stringify({id:"fixture",object:"chat.completion.chunk",choices:[{index:0,delta:{content:"ok"},finish_reason:"stop"}]})+"\n\ndata: [DONE]\n\n");
  assert.equal(JSON.parse(run(["wire-chat-text",sse,"1"])).capturedDoneDispatched,true);
  const client=join(consumer,"client.mjs");
  writeFileSync(client,`import assert from "node:assert/strict";
import {ceiling} from "handoffcut";
import {boundedTextPreview} from "handoffcut/bounded-text-preview";
import {projectPlainGraphWithCycles} from "handoffcut/json-reference-tree-receipt";
import {dagBudget,dagJsonBudget} from "handoffcut/json-dag-budget";
import {readFileSync} from "node:fs";
assert.equal(ceiling(JSON.parse(readFileSync(process.argv[2],"utf8")),["paused"]).optimum,2);
const preview=boundedTextPreview("hello",{maxUtf8:2,maxUtf16:2});
assert.equal(preview.preview,"he");
const graph={};graph.back=graph;
assert.deepEqual(projectPlainGraphWithCycles(graph).cycles,[{path:["back"],ancestor:[]}]);
const shared={text:"汉🌙"};const payload=[shared,shared];
const byteCount=Buffer.byteLength(JSON.stringify(payload));
assert.equal(dagJsonBudget(payload,{maxBytes:byteCount}).minified_utf8_bytes,byteCount);
assert.equal(dagJsonBudget(payload,{maxBytes:byteCount-1}).within_budget,false);
assert.equal(dagBudget(payload).expanded_nodes,5);
const large=Array(1000).fill({text:"汉".repeat(1024)});
assert.equal(dagJsonBudget(large,{maxBytes:4096}).within_budget,false);
assert.equal(dagJsonBudget(large,{maxBytes:4096}).minified_utf8_bytes_at_least,4097);
console.log("all package imports passed");`);
  assert.match(invoke([client,example("cross")],consumer),/all package imports passed/);
  console.log(JSON.stringify({members:expected.length,size:actual.report.size,unpackedSize:actual.report.unpackedSize,
    packageImports:4,cliInvocations:10,localMarkerExcluded:true,offlineInstall:true},null,2));
} finally {
  rmSync(work,{recursive:true,force:true});
}
