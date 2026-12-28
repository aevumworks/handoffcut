"""Local SQLite task completion with approved artifact bytes in one transaction."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import uuid

from task_graph_store import canonical, connect, encode, token, read, unique, ID, HASH

MAX_FILE=8*1024*1024
MAX_TOTAL=32*1024*1024
MAX_MANIFEST=128*1024
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")


def sha(raw):return hashlib.sha256(raw).hexdigest()


def manifest(raw,pin):
    if not isinstance(raw,bytes) or len(raw)>MAX_MANIFEST or not isinstance(pin,str) or not HASH.fullmatch(pin) or sha(raw)!=pin:
        raise ValueError("manifest approval mismatch")
    data=json.loads(raw,object_pairs_hook=unique)
    if not isinstance(data,dict) or set(data)!={"expected","task_id","artifacts"}:
        raise ValueError("invalid manifest")
    expected=data["expected"];task=data["task_id"];files=data["artifacts"]
    if (not isinstance(expected,dict) or set(expected)!={"store_id","revision","sha256"} or
        not isinstance(expected["store_id"],str) or not re.fullmatch("[0-9a-f]{32}",expected["store_id"]) or
        type(expected["revision"]) is not int or not 0<=expected["revision"]<2**63-1 or
        not isinstance(expected["sha256"],str) or not HASH.fullmatch(expected["sha256"]) or
        not isinstance(task,str) or not ID.fullmatch(task) or not isinstance(files,list) or not 1<=len(files)<=64):
        raise ValueError("invalid manifest scope")
    names=set();total=0
    for row in files:
        if not isinstance(row,dict) or set(row)!={"name","size","sha256"}:
            raise ValueError("invalid artifact declaration")
        name,size,digest=row["name"],row["size"],row["sha256"]
        if (not isinstance(name,str) or not NAME.fullmatch(name) or name.endswith(".") or name.casefold() in names or
            name.split(".")[0].upper() in {"CON","PRN","AUX","NUL",*("COM"+str(n) for n in range(1,10)),*("LPT"+str(n) for n in range(1,10))} or
            type(size) is not int or not 0<=size<=MAX_FILE or not isinstance(digest,str) or not HASH.fullmatch(digest)):
            raise ValueError("invalid artifact identity")
        names.add(name.casefold());total+=size
    if total>MAX_TOTAL:raise ValueError("artifact byte budget")
    return data


def verify_payloads(data,payloads):
    if not isinstance(payloads,dict) or set(payloads)!={row["name"] for row in data["artifacts"]}:
        raise ValueError("artifact membership mismatch")
    for row in data["artifacts"]:
        raw=payloads[row["name"]]
        if not isinstance(raw,bytes) or len(raw)!=row["size"] or sha(raw)!=row["sha256"]:
            raise ValueError("artifact bytes mismatch")


def capture(stage,raw,pin):
    data=manifest(raw,pin);stage=Path(stage)
    if stage.is_symlink() or not stage.is_dir():raise ValueError("ordinary stage required")
    expected={r["name"]:r for r in data["artifacts"]}
    seen=set()
    for entry in stage.iterdir():
        if entry.name not in expected or entry.name in seen:
            raise ValueError("artifact membership mismatch")
        seen.add(entry.name)
    if seen!=set(expected):raise ValueError("artifact membership mismatch")
    result={}
    for name,row in expected.items():
        p=stage/name
        if p.is_symlink() or not p.is_file():raise ValueError("ordinary artifact required")
        with p.open("rb") as f:result[name]=f.read(row["size"]+1)
    verify_payloads(data,result)
    return result


def init(path,rows):
    body=encode(rows)
    with Path(path).open("xb"):pass
    with closing(connect(path,True)) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE delivery_state (singleton INTEGER PRIMARY KEY CHECK(singleton=1), store_id TEXT NOT NULL, revision INTEGER NOT NULL, body TEXT NOT NULL)")
        db.execute("CREATE TABLE seals (task_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, pin TEXT NOT NULL, manifest BLOB NOT NULL)")
        db.execute("CREATE TABLE artifacts (task_id TEXT NOT NULL, name TEXT NOT NULL, payload BLOB NOT NULL, PRIMARY KEY(task_id,name))")
        db.execute("INSERT INTO delivery_state VALUES (1,?,0,?)",(uuid.uuid4().hex,body))
        db.commit()
    return snapshot(path)


def state(db):
    row=db.execute("SELECT store_id,revision,body FROM delivery_state WHERE singleton=1").fetchone()
    if row is None or not isinstance(row[0],str) or not re.fullmatch("[0-9a-f]{32}",row[0]) or type(row[1]) is not int or not 0<=row[1]<2**63:
        raise ValueError("invalid store")
    graph=canonical(json.loads(row[2]))
    if encode(graph)!=row[2]:raise ValueError("invalid graph")
    return {"store_id":row[0],"revision":row[1],"sha256":sha(row[2].encode()),"graph":graph}


def snapshot(path):
    with closing(connect(path,False)) as db:
        db.execute("BEGIN")
        result=state(db)
        result["seals"]=[{"task_id":task,"revision":rev,"manifest_sha256":pin} for task,rev,pin in db.execute("SELECT task_id,revision,pin FROM seals ORDER BY task_id")]
        db.rollback()
        return result


def commit_capture(path,raw,pin,payloads):
    # Check same immutable captured bytes, not mutable source paths.
    data=manifest(raw,pin);verify_payloads(data,payloads)
    payloads=dict(payloads)  # bytes remain immutable; isolate dict ownership
    verify_payloads(data,payloads)
    with closing(connect(path,True)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            current=state(db)
            if token(current)!=data["expected"]:
                db.rollback();return {"status":"stale","current":token(current)}
            tasks={r["id"]:r for r in current["graph"]};task=data["task_id"]
            if task not in tasks or tasks[task]["status"]=="closed":
                raise ValueError("unknown/already closed task")
            tasks[task]={**tasks[task],"status":"closed"}
            body=encode(list(tasks.values())) # refuses closing with open deps
            revision=current["revision"]+1
            db.execute("INSERT INTO seals VALUES(?,?,?,?)",(task,revision,pin,raw))
            for name,payload in payloads.items():
                db.execute("INSERT INTO artifacts VALUES(?,?,?)",(task,name,payload))
            db.execute("UPDATE delivery_state SET revision=?,body=? WHERE singleton=1",(revision,body))
            result=token(state(db))
            db.commit()
            return {"status":"sealed","current":result,"manifest_sha256":pin,"artifact_count":len(payloads)}
        except BaseException:
            db.rollback()
            raise


def inspect(path,task,pin):
    # Verify stored bytes against the caller's independently retained pin.
    with closing(connect(path,False)) as db:
        db.execute("BEGIN")
        current=state(db)
        row=db.execute("SELECT revision,pin,manifest FROM seals WHERE task_id=?",(task,)).fetchone()
        if row is None or row[1]!=pin:raise ValueError("seal unavailable")
        rev,_,raw=row;data=manifest(raw,pin)
        if (data["task_id"]!=task or data["expected"]["store_id"]!=current["store_id"] or
            rev!=data["expected"]["revision"]+1 or rev>current["revision"] or
            not any(r["id"]==task and r["status"]=="closed" for r in current["graph"])):
            raise ValueError("seal binding mismatch")
        payloads=dict(db.execute("SELECT name,payload FROM artifacts WHERE task_id=?",(task,)))
        verify_payloads(data,payloads)
        db.rollback()
        return {"status":"verified","task_id":task,"seal_revision":rev,"manifest_sha256":pin,
                "artifact_count":len(payloads),"artifact_bytes":sum(map(len,payloads.values()))}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for command in ("init","read","seal","inspect"):
        s=sub.add_parser(command);s.add_argument("database",type=Path)
        if command=="init":s.add_argument("graph",type=Path)
        if command=="seal":
            s.add_argument("manifest",type=Path);s.add_argument("stage",type=Path)
            s.add_argument("--require-manifest-sha256",required=True)
        if command=="inspect":
            s.add_argument("task_id");s.add_argument("--require-manifest-sha256",required=True)
    a=p.parse_args(argv)
    try:
        if a.command=="init":result=init(a.database,read(a.graph))
        elif a.command=="read":result=snapshot(a.database)
        elif a.command=="inspect":result=inspect(a.database,a.task_id,a.require_manifest_sha256)
        else:
            with a.manifest.open("rb") as f:raw=f.read(MAX_MANIFEST+1)
            result=commit_capture(a.database,raw,a.require_manifest_sha256,capture(a.stage,raw,a.require_manifest_sha256))
    except (OSError,sqlite3.Error,ValueError,TypeError,RecursionError) as exc:
        print(json.dumps({"status":"unavailable","error_type":type(exc).__name__}))
        return 2
    print(json.dumps(result,sort_keys=True))
    return 1 if result.get("status")=="stale" else 0


if __name__=="__main__":sys.exit(main())
