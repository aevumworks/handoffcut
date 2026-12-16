"""Compare version decisions on deliberately matched development controls."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
JSONL = """
import json,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from receiver import create,commit,seal,export
from version_decision import assess
args=json.load(sys.stdin)
with TemporaryDirectory() as d:
    root=Path(d)/"physical"
    view=Path(d)/"seen"
    create(root)
    auth={"target":"iris","other":"ochre"}
    for dest, eid, version, tick in args["events"]:
        commit(root,auth[dest],eid,tick,version)
    seal(root,31)
    contract=dict(cutoff=30,scope=tuple(auth[n] for n in args["scope"]),
                  history=args["mode"],replay=args["replay"])
    export(root,view,**contract)
    print(json.dumps(assess(root,view,**contract)))
"""
SQLITE = """
import json,sqlite3,sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from sqlite_receiver import DDL
from checked_decision import assess
args=json.load(sys.stdin)
with TemporaryDirectory() as d:
    path=Path(d)/"sink.db"
    auth={"target":"thread","other":"room"}
    rows=[(auth[n],eid,v,t) for n,eid,v,t in args["events"]]
    replayed=[]
    with closing(sqlite3.connect(path)) as db:
        db.executescript(DDL)
        with db:
            db.executemany("INSERT INTO inbox VALUES (?,?,?,?)",rows)
            if args["replay"]:
                db.execute("INSERT INTO receipts(origin,authority,effect_id,version,tick) "
                    "SELECT origin,authority,effect_id,version,tick FROM receipts "
                    "ORDER BY seq DESC LIMIT 1")
                replayed=[rows[-1][:2]]
    print(json.dumps(assess(path,scope=tuple(auth[n] for n in args["scope"]),
                           latest=args["mode"]=="latest-only",replayed=replayed)))
"""


def child(transport, program, spec):
    p = subprocess.run([sys.executable, "-B", "-c", program], cwd=ROOT / transport,
                       input=json.dumps(spec), text=True, capture_output=True, check=True)
    r = json.loads(p.stdout)
    return [r["status"], r.get("exactly_once"), r.get("at_least_once")]


def compare():
    good = ("target","e1","v2",23)
    later_wrong = ("target","e2","v1",24)
    other = ("other","e1","v2",30)
    all_scopes = ("target","other")
    tests = [
        ("receipt replay", [good], all_scopes, "full", True, ["yes","yes"]),
        ("same version twice", [good,("target","e2","v2",24)], all_scopes, "full", False, ["no","yes"]),
        ("mixed retained versions", [good,later_wrong], all_scopes, "full", False, ["no","yes"]),
        ("mixed latest wrong", [good,later_wrong], all_scopes, "latest-only", False, ["no","unknown"]),
        ("omitted authority", [good,other], ("target",), "full", False, ["unknown","yes"]),
        ("late version excluded", [good,("target","e2","v1",31)], all_scopes, "full", False, ["yes","yes"]),
        ("wrong destination only", [other], all_scopes, "full", False, ["no","no"]),
    ]
    result = []
    for name, events, scope, mode, replay, expected in tests:
        spec = dict(events=events, scope=scope, mode=mode, replay=replay)
        sqlite, jsonl = child("sqlite", SQLITE, spec), child("jsonl", JSONL, spec)
        if sqlite != jsonl or sqlite != ["ok", *expected]:
            raise ValueError((name, sqlite, jsonl, expected))
        result.append({"case":name, "exactly_once":sqlite[1], "at_least_once":sqlite[2]})
    return result


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
