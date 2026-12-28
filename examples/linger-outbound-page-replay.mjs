import {createHash} from "node:crypto";
import {readFile,writeFile,copyFile,mkdtemp,rm} from "node:fs/promises";
import {pathToFileURL} from "node:url";
import {join} from "node:path";
import {tmpdir} from "node:os";
import {admitOutboundPage,classifyOutboundPage} from "../outbound-page-receipt.mjs";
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
  const old='return (await res.json()) as InternalIMChannelOutboundPage;';
  if(native.split(old).length!==2)throw Error("source branch absent");
  const baselinePath=join(root,"client-original.ts"), candidatePath=join(root,"client-candidate.ts");
  await writeFile(baselinePath,native);
  // Use URL directly (not pathname) so Windows drive paths remain valid.
  const candidate='import {admitOutboundPage} from '+JSON.stringify(new URL("../outbound-page-receipt.mjs",import.meta.url).href)+';\n'+native.replace(old,'return admitOutboundPage(await res.json());');
  await writeFile(candidatePath,candidate);
  const oldClass=(await import(pathToFileURL(baselinePath).href)).HttpChannelsTeamHubClient;
  const newClass=(await import(pathToFileURL(candidatePath).href)).HttpChannelsTeamHubClient;
  const page={room_id:"room",another_me_actor_id:"agent",human_actor_id:"human",latest_room_seq:6,has_more:true,items:[]};
  const event={room_seq:5,event_type:"message_created",author_actor_id:"agent",message_kind:"conversation"};
  const cases=[
    ["empty_projected",page],["empty_final",{...page,has_more:false}],
    ["valid_event",{...page,items:[event]}],
    ["missing_page",{}],["missing_items",{...page,items:undefined}],
    ["null_items",{...page,items:null}],["wrong_items",{...page,items:"wrong"}],
    ["missing_room",{...page,room_id:undefined}],["missing_agent",{...page,another_me_actor_id:undefined}],
    ["missing_human",{...page,human_actor_id:undefined}],
    ["string_watermark",{...page,latest_room_seq:"6"}],["unsafe_watermark",{...page,latest_room_seq:2**53}],
    ["wrong_more",{...page,has_more:"false"}],["null_event",{...page,items:[null]}],
    ["missing_seq",{...page,items:[{...event,room_seq:undefined}]}],
    ["unknown_event",{...page,items:[{...event,event_type:"unknown"}]}],
    ["wrong_actor",{...page,items:[{...event,author_actor_id:1}]}],
    ["null_body",null],["server_error",page,500],["network_error",page,0],
  ];
  const rows=[];
  for(const [name,body,status=200] of cases){
    const run=async(Class)=>{
      const fetchImpl=async()=>{if(!status)throw Error("fictional network error");return new Response(JSON.stringify(body),{status});};
      const result=await new Class({baseUrl:"http://127.0.0.1:1",credential:"fictional",fetchImpl}).listOutbound("fictional",0,50);
      return {returned:result!==undefined,truthy:!!result,shape_observed:!!admitOutboundPage(result)};
    };
    const original=await run(oldClass),candidate=await run(newClass);
    const expected=rows.length<3;
    if(candidate.returned!==expected||candidate.shape_observed!==expected||classifyOutboundPage(body).advance_authorized)
      throw Error(name);
    rows.push({case:name,original,candidate});
  }
  if(rows.slice(3,17).some(r=>!r.original.truthy||r.original.shape_observed))throw Error("unexpected baseline");
  console.log(JSON.stringify({source_sha256:sha,actual_mock_client_calls:40,results:rows},null,2));
}finally{await rm(root,{recursive:true,force:true});}
