import {registerHooks} from "node:module";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {pathToFileURL} from "node:url";
import {resolve,extname} from "node:path";
import {reset,state} from "./stub-state.mjs";
const variant=process.argv[2],file=process.argv[3];
const pins={baseline:"6c7a2005d1a2054dfa0deb2ca3708a5ab1966d3e1f5dcbf284a22f0b71968189",upstream:"efd5cb243a06ff5634abb103bb74ae61630ee54ce16d415002489cefd1509278"};
if(!Object.hasOwn(pins,variant)||!file||extname(file)!==".ts")throw Error("pass pinned baseline/upstream source .ts");
const subject=pathToFileURL(resolve(file)).href;
const bytes=readFileSync(new URL(subject));
if(createHash("sha256").update(bytes).digest("hex")!==pins[variant])throw Error("pinned source SHA-256 differs");

const maps={"node:fs/promises":"stub-fs.mjs","@google/gemini-cli-core":"stub-core.mjs","./sessionUtils.js":"stub-session.mjs"};
registerHooks({resolve(spec,ctx,next){if(ctx.parentURL===subject){if(Object.hasOwn(maps,spec))return {url:new URL(maps[spec],import.meta.url).href,shortCircuit:true};if(spec!=="node:path")throw Error("unexpected source import");}return next(spec,ctx);},load(url,ctx,next){if(url===subject)return {format:"module-typescript",source:bytes,shortCircuit:true};return next(url,ctx);}});
const lib=await import(subject);
const config={storage:{getProjectTempDir:()=>"/fixture"},getSessionId:()=>"current",getDebugMode:()=>false};
const examples=[["disabled",{enabled:false,maxAge:"1h"}],["short_age",{enabled:true,maxAge:"1h"}],["zero_count",{enabled:true,maxCount:0}],["negative_count",{enabled:true,maxCount:-1}],["malformed_age_count",{enabled:true,maxAge:"bad",maxCount:1}],["missing_method",{enabled:true}],["valid_age",{enabled:true,maxAge:"2d"}],["valid_count",{enabled:true,maxCount:2}],["valid_short_age_with_min",{enabled:true,maxAge:"1h",minRetention:"1h"}],["bad_min_default",{enabled:true,maxAge:"1h",minRetention:"bad"}]];
const rows=[];
for(const [name,retention] of examples){
  const settings={general:{sessionRetention:retention}};
  reset();const session=await lib.cleanupExpiredSessions(config,settings);const sessionActions=state.actions.slice();const sessionWarnings=state.warnings.slice();
  reset();const tool=await lib.cleanupToolOutputFiles(settings,false,"/fixture");const toolActions=state.actions.slice();const toolWarnings=state.warnings.slice();
  rows.push({name,session,tool,sessionActions,toolActions,sessionWarnings,toolWarnings});
}
console.log(JSON.stringify(rows,null,2));
