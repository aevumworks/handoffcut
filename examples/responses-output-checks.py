"""Independent exact output view CLI tests without an SDK."""
import copy,hashlib,json,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]
life=[{"type":"response.created","class":"ResponseCreatedEvent","sequence":0,
       "response_class":"Response","response_id":"fixture","status":"in_progress"},
      {"type":"response.completed","class":"ResponseCompletedEvent","sequence":3,
       "response_class":"Response","response_id":"fixture","status":"completed"}]
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
items=[{"type":"message","class":"ResponseOutputMessage","id":"msg","status":"completed",
        "phase":None,"text_sha256":[sha("文本")]},
       {"type":"function_call","class":"ResponseFunctionToolCall","id":"call","status":"completed",
        "call_id":"owner","name":"lookup","arguments_sha256":sha("{}")}]
good={"lifecycle":life,"item_done":[{"class":"ResponseOutputItemDoneEvent","sequence":i+1,"index":i,"item":item}
                                    for i,item in enumerate(items)],"terminal_items":items}
cases=[(good,0)]
for field,value in (("terminal_items",items[:1]),("item_done",good["item_done"][:1]),("terminal_items",items[::-1])):
    bad=copy.deepcopy(good);bad[field]=value;cases.append((bad,1))
for field,value in (("index",0),("sequence",1),("class","OtherEvent")):
    bad=copy.deepcopy(good);bad["item_done"][1][field]=value;cases.append((bad,1))
for field,value in (("id","other"),("status","incomplete"),("arguments_sha256",sha('{"x":1}'))):
    bad=copy.deepcopy(good);bad["terminal_items"][1]={**items[1],field:value};cases.append((bad,1))
with TemporaryDirectory() as tmp:
    root=Path(tmp);a=root/"approved";b=root/"observed";a.write_bytes(b'{"response_id":"fixture"}')
    args=[sys.executable,"-S","-B",str(ROOT/"responses_output_receipt.py"),str(a),str(b),
          "--require-approved-sha256",hashlib.sha256(a.read_bytes()).hexdigest()]
    for observed,code in cases:
        b.write_text(json.dumps(observed),encoding="utf8")
        result=subprocess.run(args,capture_output=True,timeout=15)
        if result.returncode!=code:raise RuntimeError(result.stderr)
        report=json.loads(result.stdout)
        if report["matches"]!=(code==0) or report["dispatch_authorized"] or report["settlement_proven"]:
            raise RuntimeError("unexpected receipt")
    args[-1]="0"*64
    if subprocess.run(args,capture_output=True,timeout=15).returncode!=2:raise RuntimeError("wrong pin")
print(f"{len(cases)+1} output CLI outcomes verified")
