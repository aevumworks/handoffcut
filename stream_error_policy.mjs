// Read-only, explicit retry decision. Does not perform any network action.
import {readFileSync,statSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const exact=(v,keys)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).sort().join('|')===keys.slice().sort().join('|');
const uint=v=>Number.isSafeInteger(v)&&v>=0;
const status=v=>v===null||(uint(v)&&v>=100&&v<=599);
const transientTypes=new Set(['server_error','rate_limit_error']);
const permanentTypes=new Set(['invalid_request_error','authentication_error','permission_error']);
export function classify(o){
 if(!exact(o,['http_status','error_status','error_type','phase','received_chunks','committed_chunks','replay_authorized','effect_state'])||
    !status(o.http_status)||!status(o.error_status)||!(o.error_type===null||(typeof o.error_type==='string'&&o.error_type.length<=128))||
    !['http','stream'].includes(o.phase)||!uint(o.received_chunks)||!uint(o.committed_chunks)||o.committed_chunks>o.received_chunks||
    typeof o.replay_authorized!=='boolean'||!['none_confirmed','unknown','committed'].includes(o.effect_state)) throw Error('invalid observation');
 if(o.phase==='http'&&(o.http_status===null||o.http_status<400||o.error_status!==o.http_status||o.received_chunks!==0))throw Error('HTTP evidence');
 if(o.phase==='stream'&&(o.http_status===null||o.http_status<200||o.http_status>=300||o.error_status!==null))throw Error('stream evidence');
 const typed=transientTypes.has(o.error_type)?'transient':permanentTypes.has(o.error_type)?'permanent':'unknown';
 const code=o.phase==='http'?(o.http_status===408||o.http_status===429||o.http_status>=500?'transient':'permanent'):'unknown';
 const category=typed!=='unknown'&&code!=='unknown'&&typed!==code?'conflicting':code!=='unknown'?code:typed;
 const reasons=[];
 if(category!=='transient')reasons.push('not_confirmed_transient');
 if(!o.replay_authorized)reasons.push('replay_not_approved');
 if(o.effect_state!=='none_confirmed')reasons.push('effects_not_confirmed_absent');
 if(o.committed_chunks!==0)reasons.push('output_already_committed');
 return {category,may_retry:reasons.length===0,reasons,
   http_status:o.http_status,error_status:o.error_status,phase:o.phase,
   discard_buffer_required:reasons.length===0&&o.received_chunks>0};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 try{if(process.argv.length!==3)throw Error('usage');if(statSync(process.argv[2]).size>65536)throw Error('size');const b=readFileSync(process.argv[2]);if(b.length>65536)throw Error('size');const r=classify(JSON.parse(b));console.log(JSON.stringify(r));process.exitCode=r.may_retry?0:1;}
 catch{console.error('failure evidence unavailable');process.exitCode=2;}
}
