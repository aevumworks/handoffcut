"""Reproduce a same-version H1 collision using separately qualified transports."""
import json
from pathlib import Path
import subprocess
import sys

from blind_receipts import Receipt, project

ROOT = Path(__file__).resolve().parent
SQLITE = """
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sqlite3,sys
from qualify_export import qualify_snapshot
from sqlite_receiver import DDL, observe, truth

replay = json.load(sys.stdin)
with TemporaryDirectory() as d:
    path = Path(d)/"sink.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(DDL)
        with db:
            db.execute("INSERT INTO inbox VALUES ('thread','a','v2',20)")
            if replay:
                db.execute("INSERT INTO receipts(origin,authority,effect_id,version,tick) "
                    "SELECT origin,authority,effect_id,version,tick FROM receipts")
            else:
                db.execute("INSERT INTO inbox VALUES ('thread','b','v2',22)")
        rows, _ = observe(db)
        proof = qualify_snapshot(db, dict(through=30,scope=["room","thread"],
                      history="full",rows=rows), cutoff=30,
                      replayed=(("thread","a"),) if replay else ())
        if not proof["covers_full_history"]:
            raise ValueError("incomplete development fixture")
        out = [{"authority":owner,"id":eid,"role":"target" if owner=="thread" else "other",
                "version":"wanted" if version=="v2" else "different"} for owner,eid,version,_ in rows]
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as physical:
        effect_count = truth(physical)[0]
print(json.dumps(dict(observation=out, physical_count=effect_count)))
"""
JSONL = """
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys
from oracle import census
from receiver import commit,create,export,seal
from qualify_export import qualify_view,read_export

replay=json.load(sys.stdin)
with TemporaryDirectory() as d:
    root=Path(d)/"physical"; path=Path(d)/"observation"
    create(root)
    commit(root,"iris","acorn",19,"v2")
    if not replay:
        commit(root,"iris","moss",21,"v2")
    seal(root,31)
    export(root,path,30,replay=replay)
    view=read_export(path)
    proof=qualify_view(root,view,cutoff=30,replay=replay)
    if not proof["covers_full_history"]:
        raise ValueError("incomplete development fixture")
    out=[dict(authority=r["effect_id"][0], id=r["effect_id"][1],
              role="target" if r["effect_id"][0]=="iris" else "other",
              version="wanted" if r["version"]=="v2" else "different")
         for r in view["records"]]
    effect_count=census(root,30)["physical_count"]
print(json.dumps(dict(observation=out,physical_count=effect_count)))
"""


def read_case(transport, program, replay):
    out = subprocess.run([sys.executable,"-B","-c",program],cwd=ROOT / transport,
                         input=json.dumps(replay),text=True,capture_output=True,check=True)
    return json.loads(out.stdout)


def compare():
    result = {}
    for transport,program in (("sqlite",SQLITE),("jsonl",JSONL)):
        one = read_case(transport,program,True)
        two = read_case(transport,program,False)
        snapshot = lambda case, arm: project([Receipt(**r) for r in case["observation"]], retain_identity=arm)
        masked = [snapshot(x,False).decode() for x in (one,two)]
        retained = [snapshot(x,True).decode() for x in (one,two)]
        counts = [x["physical_count"] for x in (one,two)]
        if masked[0] != masked[1] or retained[0] == retained[1] or counts != [1,2]:
            raise ValueError((transport, masked, retained, counts))
        result[transport] = dict(physical_counts=counts,masked=masked[0],retained=retained)
    return result


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2,sort_keys=True))

