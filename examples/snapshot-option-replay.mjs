// Only two pinned pure option-selection fragments; no sandbox creation or storage.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
const [managerPath,unixPath]=process.argv.slice(2);
function source(path,expected){
 const raw=readFileSync(path);if(createHash('sha256').update(raw).digest('hex')!==expected)throw Error("source pin mismatch");
 return raw.toString('utf8');
}
const manager=source(managerPath,"dbb4f2eed02fcb2c2015ef9870efedb4f777d2d4a3371c74c129113c1bedd363");
const unix=source(unixPath,"e5a96dd48f3c7634f229a5265a32b91a89bb89a20fa81c7422a80916bfb0adc0");
const methodStart=manager.indexOf('  private resolveSnapshotSpec(');
const methodEnd=manager.indexOf('  private agentKey(',methodStart);
if(methodStart<0||methodEnd<0)throw Error("missing pinned method");
const method=manager.slice(methodStart,methodEnd);
const Manager=new Function("return "+stripTypeScriptTypes("class Receiver {"+method+"}"))();
const mergeStart=unix.indexOf('    const resolvedOptions = {',unix.indexOf('export class UnixLocalSandboxClient'));
const mergeEnd=unix.indexOf('    validateMountCredentialBoundaries(',mergeStart);
if(mergeStart<0||mergeEnd<0)throw Error("missing pinned option merge");
const merge=new Function("createArgs",stripTypeScriptTypes(unix.slice(mergeStart,mergeEnd))+"\nreturn resolvedOptions.snapshot;");
const choices=[null,"local","remote","noop"];
const expected=[];const observed=[];
for(const top of choices)for(const opt of choices)for(const client of choices){
 const opts=[top,opt,client].map(v=>v===null?undefined:{type:v});
 const sources=["run","run_options","client"];
 const mgr=new Manager();mgr.sandboxConfig={snapshot:opts[0],options:opts[1]?{snapshot:opts[1]}:{}};
 const arg=mgr.resolveSnapshotSpec({supportsDefaultOptions:true});
 const got=merge.call({options:opts[2]?{snapshot:opts[2]}:{}},{snapshot:arg,options:mgr.sandboxConfig.options});
 const selected=opts.findIndex(x=>x===got);
 const intended=opts.findIndex(x=>x!==undefined);
 const id=[top,opt,client].map(x=>x??"absent").join("/");
 observed.push({id,backend:got?.type??"absent",origin:selected>=0?sources[selected]:"default"});
 expected.push({id,backend:intended>=0?opts[intended].type:"local",origin:intended>=0?sources[intended]:"default"});
}
console.log(JSON.stringify({plan:{cases:expected},observed:{cases:observed}},null,2));
