"""Real SQLite files with synthetic request decisions; not a provider or Linger."""
import json
import sqlite3
import tempfile
from pathlib import Path
from failed_turn_receipt import review

def row(i,kind):
    return {"id":str(i),"role":"user","kind":kind,"text":"invented "+kind+" turn"}

def load(db):
    return [dict(zip(("id","role","kind","text"),r)) for r in db.execute("SELECT id,role,kind,text FROM history ORDER BY seq")]

def run_case(path,mode,kind,count):
    before=[row(0,"text")]
    db=sqlite3.connect(path)
    db.executescript("CREATE TABLE history(seq INTEGER PRIMARY KEY,id TEXT UNIQUE,role TEXT,kind TEXT,text TEXT); CREATE TABLE attempts(seq INTEGER PRIMARY KEY,status TEXT)")
    def put(i,kind):
        r=row(i,kind)
        db.execute("INSERT INTO history VALUES(?,?,?,?,?)",(i,r["id"],r["role"],r["kind"],r["text"]))
    put(0,"text");db.commit();db.close()
    outcomes=[];settled=[];failed=[]
    for i,media in enumerate([kind]*count+["text"],1):
        db=sqlite3.connect(path)
        old=load(db)
        # Declared text-only simulated provider, no actual model or network.
        accepted=all(r["kind"]=="text" for r in old) and media=="text"
        with db:
            if mode=="append_before_result" or accepted:put(i,media)
            db.execute("INSERT INTO attempts VALUES(?,?)",(i,"settled" if accepted else "failed"))
        db.close()
        if accepted:settled.append(row(i,media))
        else:failed.append(str(i))
        # Independent reopen: observe actual persisted ordered history and
        # retain the failed attempt in a distinct diagnostic ledger.
        db=sqlite3.connect(path)
        actual=load(db)
        audit=db.execute("SELECT seq,status FROM attempts ORDER BY seq").fetchall();db.close()
        check=review(before,settled,failed,actual)
        outcomes.append({"request_kind":media,"accepted":accepted,"audit":audit,"receipt":check})
    return {"mode":mode,"initial_kind":kind,"attempts":count,"runs":outcomes}

def replay():
    results=[]
    with tempfile.TemporaryDirectory() as d:
        for mode in ("append_before_result","commit_only_on_success"):
            for kind in ("image","text","audio"):
                for count in (1,3):
                    results.append(run_case(Path(d)/f"{mode}-{kind}-{count}.db",mode,kind,count))
    return {"cases":len(results),"requests":sum(len(r["runs"]) for r in results),"results":results}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
