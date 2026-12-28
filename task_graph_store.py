"""Local SQLite compare-and-commit for a fixed-roster task graph.

Explicit complete proposals only; never retry a stale proposal automatically.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import uuid

MAX_ROWS = 4096
MAX_EDGES = 65536
MAX_BYTES = 16 * 1024 * 1024
STATUSES = {"open", "in_progress", "blocked", "closed"}
ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")
HASH = re.compile(r"[0-9a-f]{64}\Z")


def canonical(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("invalid task count")
    tasks = {}
    edges = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "status", "dependencies"}:
            raise ValueError("invalid task shape")
        name, status, deps = row["id"], row["status"], row["dependencies"]
        if not isinstance(name, str) or not ID.fullmatch(name) or name in tasks:
            raise ValueError("invalid or duplicate task ID")
        if not isinstance(status, str) or status not in STATUSES or not isinstance(deps, list):
            raise ValueError("invalid task status or dependency list")
        if any(not isinstance(d, str) or not ID.fullmatch(d) for d in deps) or len(set(deps)) != len(deps):
            raise ValueError("invalid or duplicate dependency")
        edges += len(deps)
        if edges > MAX_EDGES:
            raise ValueError("dependency budget")
        tasks[name] = {"id":name,"status":status,"dependencies":sorted(deps)}
    incoming={name:0 for name in tasks}
    consumers={name:[] for name in tasks}
    for name,row in tasks.items():
        for dep in row["dependencies"]:
            if dep not in tasks:
                raise ValueError("unknown dependency")
            if row["status"]=="closed" and tasks[dep]["status"]!="closed":
                raise ValueError("closed task has open dependency")
            incoming[name]+=1
            consumers[dep].append(name)
    queue=[name for name,count in incoming.items() if count==0]
    for name in queue:
        for consumer in consumers[name]:
            incoming[consumer]-=1
            if incoming[consumer]==0:
                queue.append(consumer)
    if len(queue)!=len(tasks):
        raise ValueError("circular dependency")
    return [tasks[name] for name in sorted(tasks)]


def encode(rows):
    text=json.dumps(canonical(rows),separators=(",",":"),sort_keys=True,ensure_ascii=True)
    if len(text)>MAX_BYTES:
        raise ValueError("task graph byte budget")
    return text


def connect(path, writable):
    # mode=rw prevents accidentally creating a new store on a typo.
    return sqlite3.connect(Path(path).resolve().as_uri() + ("?mode=rw" if writable else "?mode=ro"),
                           uri=True, timeout=5, isolation_level=None)


def create(path, rows):
    text=encode(rows)
    # Never replace an existing file.
    with Path(path).open("xb"):
        pass
    with closing(connect(path, True)) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE graph (singleton INTEGER PRIMARY KEY CHECK(singleton=1), store_id TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>=0), body TEXT NOT NULL)")
        db.execute("INSERT INTO graph VALUES (1, ?, 0, ?)", (uuid.uuid4().hex,text))
        db.commit()
    return snapshot(path)


def state(db):
    row=db.execute("SELECT store_id,revision,body FROM graph WHERE singleton=1").fetchone()
    if row is None or not isinstance(row[0],str) or not re.fullmatch(r"[0-9a-f]{32}",row[0]):
        raise ValueError("invalid store identity")
    store, revision, text=row
    if type(revision) is not int or not 0<=revision<2**63 or not isinstance(text,str) or len(text)>MAX_BYTES:
        raise ValueError("invalid stored revision or graph")
    graph=canonical(json.loads(text))
    if encode(graph)!=text:
        raise ValueError("noncanonical stored graph")
    return {"store_id":store,"revision":revision,"sha256":hashlib.sha256(text.encode()).hexdigest(),"graph":graph}


def snapshot(path):
    with closing(connect(path,False)) as db:
        return state(db)


def token(state):
    return {key:state[key] for key in ("store_id","revision","sha256")}


def compare_and_commit(path, expected, proposed):
    if not isinstance(expected,dict) or set(expected)!={"store_id","revision","sha256"} or (
        not isinstance(expected["store_id"],str) or not re.fullmatch(r"[0-9a-f]{32}",expected["store_id"])
        or type(expected["revision"]) is not int or not 0<=expected["revision"]<2**63
        or not isinstance(expected["sha256"],str) or not HASH.fullmatch(expected["sha256"])):
        raise ValueError("invalid expected token")
    text=encode(proposed)
    with closing(connect(path,True)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            current=state(db)
            if token(current)!=expected:
                db.rollback()
                return {"status":"stale","current":token(current)}
            if {r["id"] for r in current["graph"]}!={r["id"] for r in proposed}:
                raise ValueError("task roster change outside scope")
            if current["revision"]==2**63-1:
                raise ValueError("revision exhausted")
            db.execute("UPDATE graph SET revision=revision+1, body=? WHERE singleton=1",(text,))
            result=token(state(db))
            db.commit()
            return {"status":"applied","current":result}
        except BaseException:
            db.rollback()
            raise


def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key]=value
    return result


def read(path):
    with Path(path).open("rb") as f:
        data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError("request byte budget")
    return json.loads(data,object_pairs_hook=unique)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    for name in ("init","read","commit"):
        p=subs.add_parser(name)
        p.add_argument("database",type=Path)
        if name!="read":
            p.add_argument("request",type=Path)
    args=parser.parse_args(argv)
    try:
        if args.command=="init":
            result=create(args.database,read(args.request))
        elif args.command=="read":
            result=snapshot(args.database)
        else:
            request=read(args.request)
            if not isinstance(request,dict) or set(request)!={"expected","proposed"}:
                raise ValueError("invalid request shape")
            result=compare_and_commit(args.database,request["expected"],request["proposed"])
    except (OSError,sqlite3.Error,ValueError,TypeError,RecursionError) as exc:
        print(json.dumps({"status":"unavailable","error_type":type(exc).__name__}))
        return 2
    print(json.dumps(result,sort_keys=True))
    return 1 if result.get("status")=="stale" else 0


if __name__=="__main__":
    sys.exit(main())
