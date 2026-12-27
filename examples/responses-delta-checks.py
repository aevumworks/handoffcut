"""SDK-free CLI tests for exact fragment, owner and done comparisons."""
import copy,hashlib,json,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]
def hash(s):return hashlib.sha256(s.encode("utf8")).hexdigest()
life=[{"type":"response.created","class":"ResponseCreatedEvent","sequence":0,"response_class":"Response","response_id":"fixture","status":"in_progress"},
      {"type":"response.completed","class":"ResponseCompletedEvent","sequence":6,"response_class":"Response","response_id":"fixture","status":"completed"}]
item={"type":"message","class":"ResponseOutputMessage","id":"msg","status":"completed","phase":None,"text_sha256":[hash("甲🌍")]}
good={"output":{"lifecycle":life,"item_done":[{"class":"ResponseOutputItemDoneEvent","sequence":5,"index":0,"item":item}],"terminal_items":[item]},
      "fragments":[{"type":"response.output_text.delta","class":"ResponseTextDeltaEvent","sequence":1,"index":0,"content":0,"item_id":"msg","value":"甲"},
                   {"type":"response.output_text.delta","class":"ResponseTextDeltaEvent","sequence":2,"index":0,"content":0,"item_id":"msg","value":"🌍"},
                   {"type":"response.output_text.done","class":"ResponseTextDoneEvent","sequence":4,"index":0,"content":0,"item_id":"msg","value":"甲🌍"}]}
cases=[(good,0)]
for row,field,value in ((0,"item_id","wrong"),(0,"content",1),(0,"value","乙"),(2,"value","different"),
                        (0,"class","Other"),(1,"sequence",1)):
    bad=copy.deepcopy(good);bad["fragments"][row][field]=value;cases.append((bad,1))
bad=copy.deepcopy(good);bad["fragments"].pop();cases.append((bad,1))
bad=copy.deepcopy(good);bad["fragments"].pop(1);cases.append((bad,1))
bad=copy.deepcopy(good);bad["fragments"].append(copy.deepcopy(bad["fragments"][0]));cases.append((bad,1))
with TemporaryDirectory() as tmp:
    root=Path(tmp);a=root/"approval";b=root/"observed";a.write_bytes(b'{"response_id":"fixture"}')
    args=[sys.executable,"-S","-B",str(ROOT/"responses_delta_receipt.py"),str(a),str(b),
          "--require-approved-sha256",hashlib.sha256(a.read_bytes()).hexdigest()]
    for observed,code in cases:
        b.write_text(json.dumps(observed,ensure_ascii=False),encoding="utf8")
        r=subprocess.run(args,capture_output=True,timeout=15)
        if r.returncode!=code:raise RuntimeError(r.stderr)
        result=json.loads(r.stdout)
        if result["matches"]!=(code==0) or result["dispatch_authorized"]:raise RuntimeError(result)
    args[-1]="0"*64
    if subprocess.run(args,capture_output=True,timeout=15).returncode!=2:raise RuntimeError("wrong pin")
print(f"{len(cases)+1} fragment CLI outcomes verified")
