// Local fixture only: no files, model, real session or network used by agent.
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
const {AgentSideConnection,ClientSideConnection,RequestError,ndJsonStream,PROTOCOL_VERSION}=await import(pathToFileURL(resolve(process.argv[2])).href);
const c2a=new TransformStream();
let captured="";
const decoder=new TextDecoder();
const a2c=new TransformStream({transform(chunk,controller){
  captured+=decoder.decode(chunk,{stream:true});controller.enqueue(chunk);
}});
let mode="initial";
const client=new ClientSideConnection(()=>({}),ndJsonStream(c2a.writable,a2c.readable));
new AgentSideConnection(()=>({
  async initialize(){return {protocolVersion:PROTOCOL_VERSION,agentCapabilities:{loadSession:true},authMethods:[]}},
  async loadSession(){
    if(mode==="generic_missing")throw new Error("fixture is absent");
    if(mode==="typed_missing")throw RequestError.resourceNotFound();
    if(mode==="internal")throw new Error("fixture read failed");
    if(mode==="overbroad_missing")throw RequestError.resourceNotFound();
    if(mode==="invalid")throw RequestError.invalidParams();
    return {};
  }
}),ndJsonStream(a2c.writable,c2a.readable));
await client.initialize({protocolVersion:PROTOCOL_VERSION,clientCapabilities:{}});
const cases=["generic_missing","typed_missing","internal","overbroad_missing","invalid","loaded"];
const clientCodes=[];
for(mode of cases){
  try{await client.loadSession({sessionId:"fictional-fixture",cwd:"/synthetic",mcpServers:[]});clientCodes.push(0)}
  catch(error){clientCodes.push(error.code)}
}
const replies=captured.trim().split("\n").map(line=>JSON.parse(line)).filter(r=>r.id!==0);
if(replies.length!==cases.length)throw Error("unexpected response roster");
const responses=replies.map((r,i)=>{
  if(r.id!==i+1||r.jsonrpc!=="2.0"||("result" in r)===("error" in r))throw Error("unexpected response shape");
  const code="result" in r?0:r.error.code;
  if(code!==clientCodes[i])throw Error("client classification differs from wire");
  return {id:r.id,code};
});
console.log(JSON.stringify({responses},null,2));
