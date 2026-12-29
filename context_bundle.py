"""Compile an explicitly pinned ordered UTF-8 context bundle; never dispatch it."""
import argparse
import json
import os
from pathlib import Path
import stat
from context_roster_receipt import roster,review,sha,unique,reject,MAX_BYTES,MAX_FILES

MAX_INPUT=2*1024*1024
MAX_FILE=1024*1024
MAX_BUNDLE=8*1024*1024
FORMAT="ordered-context-v1"

def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf8")

def checked_plan(approved,pin):
    if sha(approved)!=pin:raise ValueError("approved roster digest")
    r=roster(approved)
    if not r:raise ValueError("empty approved context")
    return r

def build(approved,pin,contents):
    wanted=checked_plan(approved,pin)
    if type(contents) is not dict or contents.keys()!=wanted.keys():
        raise ValueError("explicit approved document membership required")
    files=[];total=0
    for name,digest in wanted.items():
        raw=contents[name]
        if type(raw) is not bytes or len(raw)>MAX_FILE:
            raise ValueError("bounded literal document bytes")
        total+=len(raw)
        if total>MAX_INPUT or sha(raw)!=digest:
            raise ValueError("input byte budget or source mismatch")
        files.append({"path":name,"text":raw.decode("utf8")})
    bundle=encode({"format":FORMAT,"approved_roster_sha256":pin,"files":files})
    if len(bundle)>MAX_BUNDLE:raise ValueError("bundle byte budget")
    if not verify(approved,pin,bundle)["matched"]:raise ValueError("compiled bundle failed review")
    return bundle

def verify(approved,pin,bundle):
    checked_plan(approved,pin)
    if type(bundle) is not bytes or not 0<len(bundle)<=MAX_BUNDLE:raise ValueError("bounded bundle required")
    obj=json.loads(bundle,object_pairs_hook=unique,parse_constant=reject)
    if (type(obj) is not dict or set(obj)!={"format","approved_roster_sha256","files"}
        or obj["format"]!=FORMAT or type(obj["files"]) is not list or len(obj["files"])>4096):
        raise ValueError("unsupported bundle structure")
    observed=[];total=0
    for doc in obj["files"]:
        if type(doc) is not dict or set(doc)!={"path","text"} or type(doc["text"]) is not str:
            raise ValueError("literal UTF-8 document required")
        raw=doc["text"].encode("utf8")
        total+=len(raw)
        if len(raw)>MAX_FILE or total>MAX_INPUT:raise ValueError("document byte budget")
        observed.append({"path":doc["path"],"sha256":sha(raw)})
    r=review(approved,encode({"files":observed}),pin)
    r.update({"bundle_sha256":sha(bundle),"bundle_plan_matched":obj["approved_roster_sha256"]==pin,
              "canonical_bundle":bundle==encode(obj),"document_bytes":total,"execution_authorized":False})
    r["matched"]=r["matched"] and r["bundle_plan_matched"] and r["canonical_bundle"]
    return r

def read_selected_files(names,root,digests=None):
    """Read only explicitly listed regular files from a quiet, caller-owned directory."""
    if type(names) is not list or not 0<len(names)<=MAX_FILES:
        raise ValueError("explicit nonempty document list required")
    # Validate the entire literal roster before touching the source directory.
    names=list(roster(encode({"files":[{"path":name,"sha256":"0"*64} for name in names]})))
    if digests is not None and list(digests)!=names:
        raise ValueError("source roster does not match approved plan")
    root=root.resolve(strict=True)
    if not root.is_dir():raise ValueError("explicit source directory required")
    contents={};total=0
    for name in names:
        p=root
        for part in name.split("/"):
            p=p/part
            current=p.lstat()
            if stat.S_ISLNK(current.st_mode) or getattr(current,"st_file_attributes",0)&0x400:
                raise ValueError("linked source components unsupported")
        initial=p.lstat()
        if not stat.S_ISREG(initial.st_mode) or initial.st_size>MAX_FILE or p.resolve(strict=True)!=p:
            raise ValueError("ordinary bounded source required")
        with p.open("rb") as stream:
            before=os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or not os.path.samestat(initial,before) or before.st_size>MAX_FILE:
                raise ValueError("source identity changed")
            data=stream.read(MAX_FILE+1)
            after=os.fstat(stream.fileno())
        if (len(data)!=before.st_size or len(data)>MAX_FILE
            or (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns)
            or (digests is not None and sha(data)!=digests[name])):
            raise ValueError("source changed or wrong digest")
        total+=len(data)
        if total>MAX_INPUT:raise ValueError("total document byte budget")
        contents[name]=data
    return contents

def read_source_files(approved,pin,root):
    wanted=checked_plan(approved,pin)
    return read_selected_files(list(wanted),root,wanted)

def propose(root,names):
    """Create an unsigned proposal; callers must independently approve its digest."""
    contents=read_selected_files(names,root)
    files=[]
    for name,raw in contents.items():
        raw.decode("utf8")  # Reject inputs that the literal UTF-8 compiler cannot handle.
        files.append({"path":name,"sha256":sha(raw)})
    proposed=encode({"files":files})
    roster(proposed)
    return proposed

def write_new(path,raw,limit):
    if len(raw)>limit:raise ValueError("output file budget")
    with path.open("xb") as stream:stream.write(raw)
    if read(path,limit)!=raw:raise ValueError("candidate readback mismatch")

def read(path,limit):
    with path.open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("file byte budget")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="mode",required=True)
    proposal=sub.add_parser("propose")
    proposal.add_argument("root",type=Path)
    proposal.add_argument("proposal",type=Path)
    proposal.add_argument("--document",action="append",required=True)
    for mode in ("compile","verify"):
        q=sub.add_parser(mode)
        q.add_argument("approved",type=Path)
        if mode=="compile":q.add_argument("root",type=Path)
        q.add_argument("bundle",type=Path)
        q.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:
        if a.mode=="propose":
            raw=propose(a.root,a.document)
            write_new(a.proposal,raw,MAX_BYTES)
            print(json.dumps({"proposed_roster_sha256":sha(raw),"document_count":len(roster(raw)),
                              "approval_required":True,"execution_authorized":False},sort_keys=True))
            return 0
        approved=read(a.approved,MAX_BYTES);pin=a.require_approved_sha256
        if a.mode=="compile":
            raw=build(approved,pin,read_source_files(approved,pin,a.root))
            if read(a.approved,MAX_BYTES)!=approved:raise ValueError("approved plan changed")
            # Never replace an existing source, plan, symlink or candidate.
            write_new(a.bundle,raw,MAX_BUNDLE)
        else:
            raw=read(a.bundle,MAX_BUNDLE)
        r=verify(approved,pin,raw)
    except (ValueError,TypeError,OSError,UnicodeError,RecursionError):
        p.exit(2,"context bundle unavailable; inspect any newly created output\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])

if __name__=="__main__":raise SystemExit(main())
