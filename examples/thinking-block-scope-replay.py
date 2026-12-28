"""Native converter only, with invented opaque blocks; no provider call."""
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agents.models import chatcmpl_converter as native
from replay_field_receipt import field_sha,review

PIN="71885a4fe28096ed8ee34b97acf6180510ad65255312ba4773084e4b562a8dcc"
if version("openai-agents")!="0.30.0" or hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest()!=PIN:
    raise RuntimeError("unexpected native converter")
TARGET="anthropic/claude-fixture"
def blocks(i):
    return [{"type":"thinking","thinking":"","signature":"fixture-"+i},
            {"type":"redacted_thinking","data":"opaque-"+i}]
def metadata(i,model=TARGET):
    p={"thinking_blocks":blocks(i)}
    if model is not None:p["model"]=model
    return {"type":"reasoning","id":"rs_"+i,"summary":[],"provider_data":p}
def call(i):
    return {"type":"function_call","id":"fc_"+i,"call_id":"call_"+i,"name":"fixture","arguments":"{}"}
def output(i):
    return {"type":"function_call_output","call_id":"call_"+i,"output":"ok"}
def user():return {"role":"user","content":"fixture"}
def contract(rows):
    return {"schema":"handoffcut.tool-replay-fields.v1","turns":[
      {"call_ids":["call_"+i],"fields":{"thinking_blocks":field_sha("thinking_blocks",blocks(i))} if approved else {}}
      for i,approved in rows]}
def scoped(items,target):
    # Example independent opt-in policy, not provider semantics: only known
    # current-turn fixture records may be projected by the converter.
    boundary=max((i for i,x in enumerate(items) if x.get("role")=="user"),default=-1)
    return [x for i,x in enumerate(items) if x.get("type")!="reasoning" or
            (i>boundary and x.get("provider_data",{}).get("model")==target)]
def main():
    cases=[
      ("current_known",[user(),metadata("A"),call("A"),output("A")],TARGET,[("A",True)]),
      ("past_and_current",[user(),metadata("P"),call("P"),output("P"),user(),metadata("A"),call("A"),output("A")],TARGET,[("P",False),("A",True)]),
      ("past_only",[user(),metadata("P"),call("P"),output("P"),user(),call("A"),output("A")],TARGET,[("P",False),("A",False)]),
      ("unknown_origin",[user(),metadata("A",None),call("A"),output("A")],TARGET,[("A",False)]),
      ("wrong_model",[user(),metadata("A","anthropic/claude-other"),call("A"),output("A")],TARGET,[("A",False)]),
      ("non_claude_target",[user(),metadata("A"),call("A"),output("A")],"openai/fixture",[("A",False)]),
      ("two_current_turns",[user(),metadata("A"),call("A"),output("A"),metadata("B"),call("B"),output("B")],TARGET,[("A",True),("B",True)]),
      ("no_blocks",[user(),call("A"),output("A")],TARGET,[("A",False)]),
    ]
    results=[]
    for name,items,target,approved in cases:
        original=json.dumps(items,sort_keys=True)
        row={"case":name}
        for label,src,flag in (("disabled",items,False),("unconditional",items,True),("explicit_scope",scoped(items,target),True)):
            msgs=native.Converter.items_to_messages(src,model=target,preserve_thinking_blocks=flag)
            row[label]=review(contract(approved),msgs)["matched"]
        assert json.dumps(items,sort_keys=True)==original
        results.append(row)
    assert all(r["explicit_scope"] for r in results),results
    assert sum(r["disabled"] for r in results)==5
    assert sum(r["unconditional"] for r in results)==5
    print(json.dumps({"sdk":version("openai-agents"),"source_sha256":PIN,
          "provider_called":False,"cases":results},sort_keys=True))
if __name__=="__main__":main()
