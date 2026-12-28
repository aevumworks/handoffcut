// All file I/O in this experiment is restricted to newly created fixture names.
import {mkdtempSync,readdirSync,readFileSync,writeFileSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {spawnSync} from "node:child_process";
import {createHash} from "node:crypto";
import {displayName,encodeFilenameRoster} from "../filename-identity-receipt.mjs";

export function displayDigest() {
  const h=createHash("sha256");
  const add=raw=>{
    const text=Buffer.from(displayName(raw),"utf8"), n=Buffer.alloc(4);
    n.writeUInt32BE(text.length);h.update(n);h.update(text);
  };
  for(let x=0;x<256;x++)for(let y=0;y<256;y++)add(Buffer.from([x,y]));
  const boundaries=["efbbbf","f09f9880","f48fbfbf","f4908080","eda080","e08080","c0af","e282","f09f98","e2c2a9","e282ac","f09f9880efbbbf"];
  for(const b of boundaries)add(Buffer.from(b,"hex"));
  return h.digest("hex");
}

export function nativeReplay(){
  if(process.platform==="win32")throw new Error("native POSIX byte-name fixture only");
  const dir=mkdtempSync(join(tmpdir(),"filename-identity-"));
  const prefix=Buffer.from(dir+"/");
  const names=[Buffer.from("66e92e747874","hex"),Buffer.from("66ff2e747874","hex"),Buffer.from("f�.txt")];
  try{
    for(let i=0;i<names.length;i++)writeFileSync(Buffer.concat([prefix,names[i]]),String(i),{flag:"wx"});
    const listed=readdirSync(dir),raw=readdirSync(dir,{encoding:"buffer"});
    const ordered=names.map(n=>raw.find(r=>r.equals(n)));
    if(ordered.some(x=>!x)||raw.length!==names.length)throw new Error("fixture roster mismatch");
    const envelope=encodeFilenameRoster(ordered);
    // Known fixture only; the decoded name is checked against the fixture's
    // literal third entry before reading to demonstrate the incorrect alias.
    if(!listed.every(x=>x==="f�.txt"))throw new Error("unexpected string decoding");
    const stringReads=listed.map(x=>readFileSync(Buffer.concat([prefix,Buffer.from(x)]),"utf8"));
    const exactReads=ordered.map(x=>readFileSync(Buffer.concat([prefix,x]),"utf8"));
    const py=spawnSync(process.env.PYTHON||"python",["-S","-B","-c",
      "import sys; from filename_identity_receipt import verify_roster; sys.exit(0 if verify_roster(sys.stdin.read(),[bytes.fromhex('66e92e747874'),bytes.fromhex('66ff2e747874'),bytes.fromhex('66efbfbd2e747874')]) else 1)"
    ],{input:envelope,encoding:"utf8",timeout:10000});
    if(py.error||py.status!==0)throw new Error("independent Python receipt failed");
    return {native_entries:raw.length,distinct_default_labels:new Set(listed).size,
      default_read_markers:stringReads,exact_read_markers:exactReads,
      python_receiver_matches:true,display_digest:displayDigest(),display_cases:65548};
  }finally{rmSync(dir,{recursive:true,force:true});}
}

if(process.argv[1]&&new URL(import.meta.url).pathname.endsWith("/node-filename-identity-replay.mjs")&&
   process.argv[1].replaceAll("\\","/").endsWith("/node-filename-identity-replay.mjs")){
  console.log(JSON.stringify(nativeReplay()));
}
