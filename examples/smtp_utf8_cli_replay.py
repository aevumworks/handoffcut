"""Real CPython mock command captures scored without message content."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from examples.smtp_utf8_replay import Fixture,ASCII,UTF8,BODY
def encode(obj):return json.dumps(obj,sort_keys=True).encode()
def replay():
    results=[]
    for label,recips,opt in (("utf8",[UTF8],True),("ascii",["recipient@example.invalid"],False),("mixed",[ASCII,UTF8],True),("stale_utf8",[UTF8],False)):
        fixture=Fixture();fixture.sendmail(ASCII,[UTF8],BODY,mail_options=("SMTPUTF8",))
        start=len(fixture.sock.lines)
        fixture.sendmail(ASCII,recips,BODY,mail_options=("SMTPUTF8",) if opt else ())
        wire=fixture.sock.lines[start:];fixture.close()
        plan=encode({"sender":ASCII,"recipients":recips,"smtputf8":opt,"server_supports":True})
        pin=hashlib.sha256(plan).hexdigest()
        observed={"plan_sha256":pin,"commands_hex":[b.hex() for b in wire[:-1]],"data_write_observed":True}
        cases=[(label,observed,pin,2 if label=="stale_utf8" else 0)]
        if label=="mixed":
            cases += [("missing_recipient",observed|{"commands_hex":observed["commands_hex"][:1]+observed["commands_hex"][2:]},pin,1),
                ("no_data_write",observed|{"data_write_observed":False},pin,1),
                ("wrong_plan_pin",observed,"0"*64,2)]
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"approved.json",Path(d)/"observed.json";a.write_bytes(plan)
            for name,obj,key,expected in cases:
                raw=encode(obj);b.write_bytes(raw)
                call=subprocess.run([sys.executable,"-S","-B","smtp_envelope_receipt.py",str(a),str(b),"--require-approved-sha256",key],capture_output=True)
                assert call.returncode==expected,call.stderr
                assert a.read_bytes()==plan and b.read_bytes()==raw
                results.append({"case":name,"exit":call.returncode})
    return {"decisions":results}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
