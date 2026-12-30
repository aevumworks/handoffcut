import fs from "node:fs";
import {createHash} from "node:crypto";
import {stripTypeScriptTypes} from "node:module";
const read=(path,pin)=>{
 const bytes=fs.readFileSync(path);if(createHash("sha256").update(bytes).digest("hex")!==pin)throw Error("source pin mismatch");
 return bytes.toString("utf8");
};
const client=read(process.argv[2],"e50ca244e3e36702a82a86f787fb713fa62252f5528a8580a6c698c629709cdc");
const executor=read(process.argv[3],"d1dfe4e776340b307cf873ee12140738cefacaf46f4b76c4ab22e293cdfd9f8b");
if(!executor.includes("await globalMcpManager.maybeDiscoverMcpServer(name, config, {")||!executor.includes("globalMcpManager.removeRegistries({"))throw Error("callsite fixture changed");
const extract=(start,end)=>{const a=client.indexOf(start),b=client.indexOf(end,a+start.length);if(a<0||b<a)throw Error("method boundary");return client.slice(a,b).trim()};
const discover=extract("  async discoverInto(","\n  /**\n   * Unregisters registries");
const remove=extract("  removeRegistries(","\n  /**\n   * Disconnects");
const manager=read(process.argv[4],"acb5bb03c2c93b457eafc7029516b0f4e5d7d0514459c6c9a7311cfbfc46d6ca");
if(!manager.includes("registries ??") || !manager.includes("toolRegistry: this.mainToolRegistry") || !manager.includes("client.removeRegistries(registries)"))throw Error("manager callsites changed");
const context={};
function build(){
 const source=`class RegistryClient {
  registeredRegistries=new Set();activeDiscoveryAbortControllers=new Set();serverName="mock";
  assertConnected() {}
  fetchPrompts(){return []}
  discoverTools(){return []}
  discoverResources(){return [{uri:"synthetic"}]}
  updateResourceRegistry() {}
  ${discover}
  ${remove}
 }`;
 return new Function("validateMcpPolicyToolNames","coreEvents",stripTypeScriptTypes(source,{mode:"transform"})+";return RegistryClient;")(()=>[],{emitFeedback(){}});
}
const C=build();
function fixture(){
 return {toolRegistry:{getMessageBus(){return {}},registerTool(){},sortTools(){}},promptRegistry:{registerPrompt(){}},resourceRegistry:{}};
}
const mode=process.argv[5],pin=process.argv[6];
if(!["fresh_wrapper","same_handle"].includes(mode)||!/^([a-f0-9]{64})$/.test(pin))throw Error("mode and plan pin required");
const clients=Array.from({length:2},()=>new C()),refreshes=[];
const lives=[];
for(let j=0;j<2;j++){
  const alive={...fixture(),lease:"live-s"+j};lives.push(alive);await clients[j].discoverInto(context,alive);
}
function snap(marker) {
  for(let j=0;j<2;j++)refreshes.push({id:marker+"-s"+j,server:"s"+j,
    leases:[...clients[j].registeredRegistries].map(r=>r.lease)});
}
for(let i=1;i<=25;i++){
  const components=fixture();
  const handles=[];
  for(let j=0;j<2;j++){
    const wrapper={...components,lease:"task-"+i+"-s"+j};handles.push(wrapper);
    await clients[j].discoverInto(context,wrapper);
  }
  for(let j=0;j<2;j++)clients[j].removeRegistries(mode==="same_handle"?handles[j]:{...components,lease:handles[j].lease});
  if(i===1||i===25)snap("after-"+i);
}
for(let j=0;j<2;j++)clients[j].removeRegistries(lives[j]);
snap("after-live-release");
if(clients.some(x=>x.activeDiscoveryAbortControllers.size!==0))throw Error("discovery controllers leaked");
console.log(JSON.stringify({schema:"registry-lifecycle-capture-v1",plan_sha256:pin,refreshes}));
