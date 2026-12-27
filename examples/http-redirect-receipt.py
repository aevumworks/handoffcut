"""Closed loopback redirect replay; observe committed effects separately from HTTP."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import threading

import httpx

ROOT=Path(__file__).resolve().parents[1]
BODY=b'{"record":"demo-17","version":2}'
PIN=hashlib.sha256(BODY).hexdigest()
CASES={
    "direct":(None,False,"/approved",True),
    **{str(code):(code,False,"/approved",True) for code in (301,302,303,307,308)},
    "307_commit_before_redirect":(307,True,"/approved",True),
    "307_wrong_destination":(307,False,"/alternate",True),
    "307_not_followed":(307,False,"/approved",False),
}


def summary(rows):
    # The fixture's independently authored intent is one matching effect,
    # with the approved destination and exact original body.
    approved={"authority":"closed-redirect-receiver","operation":"demo-17",
              "target":"/approved","payloadSha256":PIN}
    export={"complete":True,"operation":"demo-17","effects":[
        {"authority":"closed-redirect-receiver","effectId":str(i),"operation":"demo-17",
         "target":route,"payloadSha256":digest} for i,route,digest in rows]}
    with TemporaryDirectory() as tmp:
        contract=Path(tmp)/"approved.json"
        contract.write_text(json.dumps(approved),encoding="utf8")
        pin=hashlib.sha256(contract.read_bytes()).hexdigest()
        run=subprocess.run(["node",str(ROOT/"cli.mjs"),"delivery-gate",str(contract),"-",
                            "--require-contract-sha256",pin],
                           input=json.dumps(export),text=True,capture_output=True,timeout=15)
    result=json.loads(run.stdout)
    assert run.returncode==int(result["exactlyOnce"]!="yes")
    assert result["contractSha256"]==pin and result["distinctEffects"]==len(rows)
    return {key:result[key] for key in ("exactlyOnce","atLeastOnce")}


def case(path,code,early,target,follow):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY,route TEXT,digest TEXT)")
        db.commit()
    observed=[]
    failures=[]

    def commit(route,body):
        with closing(sqlite3.connect(path)) as db:
            db.execute("INSERT INTO effects(route,digest) VALUES(?,?)",
                       (route,hashlib.sha256(body).hexdigest()))
            db.commit()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def handle_request(self,method):
            try:
                body=self.rfile.read(int(self.headers.get("Content-Length","0")))
                observed.append({"method":method,"route":self.path,"body_matches":body==BODY})
                if self.path=="/start" and code is not None:
                    # Deliberately model a gateway which commits to the
                    # approved logical receiver before returning a redirect.
                    if early:commit("/approved",body)
                    self.send_response(code)
                    self.send_header("Location",target)
                elif self.path in {"/approved","/alternate"}:
                    if method=="POST":commit(self.path,body)
                    self.send_response(200)
                else:
                    self.send_response(404)
                self.send_header("Content-Length","0")
                self.end_headers()
            except Exception as exc:
                failures.append(repr(exc))
                raise
        def do_POST(self):self.handle_request("POST")
        def do_GET(self):self.handle_request("GET")

    with HTTPServer(("127.0.0.1",0),Handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            source="/approved" if code is None else "/start"
            with httpx.Client(trust_env=False,follow_redirects=follow,timeout=5) as client:
                response=client.post(f"http://127.0.0.1:{server.server_port}{source}",content=BODY)
                observation={"final_status":response.status_code,
                             "history":[r.status_code for r in response.history]}
        finally:
            server.shutdown()
            thread.join(5)
        if thread.is_alive() or failures:raise RuntimeError("fixture did not settle")
    with closing(sqlite3.connect(path)) as db:
        rows=db.execute("SELECT id,route,digest FROM effects ORDER BY id").fetchall()
    return {**observation,"requests":observed,"committed_rows":len(rows),
            "receipt":summary(rows)}


def replay():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        results={name:case(root/(name+".sqlite"),*args)
                 for name,args in CASES.items()}
    expected={
        "direct":(200,1,"yes","yes"),
        "301":(200,0,"no","no"),"302":(200,0,"no","no"),"303":(200,0,"no","no"),
        "307":(200,1,"yes","yes"),"308":(200,1,"yes","yes"),
        "307_commit_before_redirect":(200,2,"yes","no"),
        "307_wrong_destination":(200,1,"no","no"),
        "307_not_followed":(307,0,"no","no"),
    }
    for name,(status,count,at_least,exact) in expected.items():
        r=results[name]
        assert (r["final_status"],r["committed_rows"],r["receipt"]["atLeastOnce"],
                r["receipt"]["exactlyOnce"])==(status,count,at_least,exact),name
        if name in {"301","302","303"}:
            assert r["requests"][-1]=={"method":"GET","route":"/approved","body_matches":False}
        if name in {"307","308","307_commit_before_redirect","307_wrong_destination"}:
            assert r["requests"][-1]["method"]=="POST" and r["requests"][-1]["body_matches"]
    return results


if __name__=="__main__":
    print(json.dumps(replay(),indent=2,sort_keys=True))
