"""No-install trial for the captured JSON envelope checker, only invented data."""
import hashlib,json,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]
def emit(o):return json.dumps(o,separators=(",",":")).encode()
def choice(i):return {"index":i,"finish_reason":"stop","message":{"role":"assistant","content":"fictional-control"}}
def envelope(choices):return {"object":"chat.completion","id":"fictional","model":"fictional","created":1,"choices":choices}
def main():
    proper=emit(envelope([choice(0)]));two=emit(envelope([choice(1),choice(0)]))
    cases=[("qualified",proper,200,"application/json",1,0,None),
           ("two_choices",two,200,"application/json",2,0,None),
           ("http_200_error",b'{"error":{"message":"fictional-private-text"}}',200,"application/json",1,1,"error_member"),
           ("blank",b"",200,"application/json",1,1,"invalid_json"),
           ("cutoff",b'{"choices":',200,"application/json",1,1,"invalid_json"),
           ("duplicate_index",emit(envelope([choice(0),choice(0)])),200,"application/json",2,1,"choice_identity"),
           ("duplicate_key",proper[:-1]+b',"choices":[]}',200,"application/json",1,1,"invalid_json"),
           ("wrong_type",proper,200,"text/plain",1,1,"content_type"),
           ("wrong_status",proper,400,"application/json",1,1,"http_status")]
    rows=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name,raw,status,mime,n,code,reason in cases:
            body=root/(name+".body");body.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            args=[sys.executable,"-S","-B","-m","chat_json_body_receipt",str(body),"--status",str(status),
                  "--content-type",mime,"--expected-choices",str(n),"--require-body-sha256",pin]
            result=subprocess.run(args,cwd=ROOT,capture_output=True,timeout=15)
            if result.returncode!=code:raise ValueError("unexpected receipt")
            report=json.loads(result.stdout)
            if (report["reason"]!=reason or report["body_sha256"]!=pin or report["envelope_qualified"]!=(code==0)
                    or report["business_completion_verified"] or report["retry_authorized"]
                    or b"fictional-private-text" in result.stdout or b"fictional-control" in result.stdout):
                raise ValueError("receipt mismatch")
            if body.read_bytes()!=raw:raise ValueError("capture changed")
            rows.append({"case":name,"exit":code,"reason":reason})
        wrong=subprocess.run(args[:-1]+["0"*64],cwd=ROOT,capture_output=True,timeout=15)
        if wrong.returncode!=2 or wrong.stdout:raise ValueError("stale pin not refused")
        rows.append({"case":"stale_pin","exit":2,"reason":"unavailable"})
    print(json.dumps({"cases":rows,"captures_unchanged":True,"no_sdk_or_network":True},sort_keys=True))
if __name__=="__main__":main()
