import {createHash} from "node:crypto";
import {readFile,writeFile,copyFile,mkdtemp,rm} from "node:fs/promises";
import {pathToFileURL} from "node:url";
import {join} from "node:path";
import {tmpdir} from "node:os";
import {admitBindingRoster,classifyBindingRoster} from "../binding-roster-receipt.mjs";
const [source,bridge]=process.argv.slice(2);
const check=async(path,expected)=>{
  const b=await readFile(path);
  if(createHash("sha256").update(b).digest("hex")!==expected)throw Error("pin mismatch");
  return b.toString("utf8");
}
const sha="f055d3aace37171f1ce6f13835f608ce0ca39ebc08b0d454f3bb5bf4ee84b8c0";
const text=await check(source,sha);
await check(bridge,"0c7a73c9e193f2225062393c83575c321c638c40abdab349210fa368de5e594b");
const root=await mkdtemp(join(tmpdir(),"linger-roster-"));
try{
  await copyFile(bridge,join(root,"bridge.ts"));
  await writeFile(join(root,"package.json"),'{"type":"module"}');
  // Exact full class with only a test-local import path substitution.
  const native=text.replace('"@linger/service-kit/channel-bridge"','"./bridge.ts"');
  if(native===text)throw Error("source import absent");
  const old='return Array.isArray(body.bindings) ? body.bindings : [];';
  if(native.split(old).length!==2)throw Error("source branch absent");
  const baselinePath=join(root,"client-original.ts"), candidatePath=join(root,"client-candidate.ts");
  await writeFile(baselinePath,native);
  // Use URL directly (not pathname) so Windows drive paths remain valid.
  const candidate='import {admitBindingRoster} from '+JSON.stringify(new URL("../binding-roster-receipt.mjs",import.meta.url).href)+';\n'+native.replace(old,'return admitBindingRoster(body);');
  await writeFile(candidatePath,candidate);
  const oldClass=(await import(pathToFileURL(baselinePath).href)).HttpChannelsTeamHubClient;
  const newClass=(await import(pathToFileURL(candidatePath).href)).HttpChannelsTeamHubClient;
  const active=["a","b"];
  const cases=[
    ["both",{bindings:[{id:"a",enabled:true},{id:"b",enabled:true}]}],
    ["explicit_empty",{bindings:[]}],
    ["explicit_disable",{bindings:[{id:"a",enabled:false},{id:"b",enabled:true}]}],
    ["missing_bindings",{}],
    ["null_bindings",{bindings:null}],
    ["wrong_type",{bindings:"empty"}],
    ["missing_id",{bindings:[{enabled:true}]}],
    ["padded_id",{bindings:[{id:"a ",enabled:true}]}],
    ["nonboolean_enabled",{bindings:[{id:"a",enabled:"true"}]}],
    ["duplicate_id",{bindings:[{id:"a",enabled:true},{id:"a",enabled:false}]}],
    ["null_entry",{bindings:[null]}],
    ["null_body",null],
    ["http_500",{bindings:[]},500],
    ["network_error",{},0],
  ];
  function project(roster){
    if(roster===undefined)return {status:"unavailable",inferred_absent:[]};
    try{
      const wanted=new Set(roster.filter(b=>b.enabled).map(b=>b.id));
      return {status:"observed",inferred_absent:active.filter(id=>!wanted.has(id))};
    }catch{return {status:"invalid_entry",inferred_absent:[]};}
  }
  const rows=[];
  for(const [name,body,status=200] of cases){
    const run=async(Class)=>{
      const fetchImpl=async()=>{if(!status)throw new Error("fictional transport error");
        return new Response(JSON.stringify(body),{status,headers:{"content-type":"application/json"}});};
      return project(await new Class({baseUrl:"http://127.0.0.1:1",credential:"fictional",fetchImpl}).listEnabledBindings());
    };
    const original=await run(oldClass),candidate=await run(newClass);
    if(status===200){
      const advisory=classifyBindingRoster(body,active);
      if(advisory.status!==candidate.status||JSON.stringify(advisory.inferred_absent)!==JSON.stringify(candidate.inferred_absent)||advisory.removal_authorized)
        throw Error("candidate/advisory disagreement");
    }
    rows.push({case:name,original,candidate});
  }
  if(rows[0].candidate.inferred_absent.length||rows[1].candidate.inferred_absent.length!==2||
     rows[2].candidate.inferred_absent.join()!=="a"||
     rows.slice(3).some(r=>r.candidate.status!=="unavailable")||
     rows.slice(3).filter(r=>r.original.inferred_absent.length>0).length!==7)
    throw Error(JSON.stringify(rows));
  console.log(JSON.stringify({source_sha256:sha,actual_mock_client_calls:28,results:rows},null,2));
}finally{await rm(root,{recursive:true,force:true});}
