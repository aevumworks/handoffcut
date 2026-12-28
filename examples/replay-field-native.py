"""Execute the installed SDK converter with opaque fictional field markers."""
import hashlib
import inspect
import json
from importlib.metadata import version
from pathlib import Path
import sys
import textwrap
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from replay_field_receipt import review,sha
from agents.models import chatcmpl_converter as m

PIN="4463a7f7db6c60cea575592654e2f9be7c0edc4ab04b1d48f53f6c5f9f26fe3a"
if version("openai-agents")!="0.28.0" or hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()!=PIN:
    raise RuntimeError("SDK source pin")
def msg(i):
    return {"id":"msg_"+i,"type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":"fixture-message-"+i,"annotations":[]}]}
def metadata(i,field,model="deepseek-reasoner"):
    token="opaque-fixture-"+i
    item={"id":"rs_"+i,"type":"reasoning","summary":[{"type":"summary_text","text":token}]}
    if field=="reasoning":
        item["content"]=[{"type":"reasoning_text","text":token}]
        item["provider_data"]={"model":model,m._CHAT_COMPLETIONS_REASONING_FIELD_KEY:"reasoning"}
        item["summary"]=[]
    return item
def call(i):
    return {"id":"fc_"+i,"type":"function_call","call_id":"call_"+i,"name":"fixture","arguments":"{}"}
def output(i):return {"type":"function_call_output","call_id":"call_"+i,"output":"ok"}
def contract(rows):
    return {"schema":"handoffcut.tool-replay-fields.v1","turns":[{"call_ids":["call_"+i],"fields":{field:sha("opaque-fixture-"+token)} if field else {}} for i,field,token in rows]}
source=textwrap.dedent(inspect.getsource(m.Converter.items_to_messages.__func__))
old='''            pending_reasoning_content = None
            pending_reasoning = None'''
# Restrict exact replacement to the nested flush block only.
old='''            # prevents stale reasoning_content from contaminating later turns
            pending_reasoning_content = None
            pending_reasoning = None'''
# Dedent produces eight more spaces than this at nested depth.
old='''                # prevents stale reasoning_content from contaminating later turns
                pending_reasoning_content = None
                pending_reasoning = None'''
if source.count(old)!=1:raise RuntimeError("candidate source extent")
new='''                if clear_pending_reasoning:
                    pending_reasoning_content = None
                    pending_reasoning = None'''
ns=dict(vars(m));exec(compile(source.replace(old,new),"<reporter candidate>","exec"),ns)
candidate=ns["items_to_messages"].__get__(None,m.Converter)
rows=[]
for field in ["reasoning_content","reasoning"]:
    a=metadata("A",field)
    b=metadata("B",field)
    cases=[
      ("no_prior",[a,msg("A"),call("A"),output("A")],[("A",field,"A")]),
      ("prior_text",[msg("prior"),a,msg("A"),call("A"),output("A")],[("A",field,"A")]),
      ("two_turns",[msg("prior"),a,msg("A"),call("A"),output("A"),msg("middle"),b,msg("B"),call("B"),output("B")],[("A",field,"A"),("B",field,"B")]),
      ("explicit_user_boundary",[msg("prior"),a,{"role":"user","content":"fixture"},msg("A"),call("A"),output("A")],[("A",None,None)]),
      ("replacement",[msg("prior"),a,b,msg("B"),call("B"),output("B")],[("B",field,"B")]),
      ("prior_call_finished",[msg("prior"),call("P"),output("P"),a,msg("A"),call("A"),output("A")],[("P",None,None),("A",field,"A")]),
    ]
    if field=="reasoning":
        cases.append(("wrong_model",[metadata("A",field,"other-model"),msg("A"),call("A"),output("A")],[("A",None,None)]))
    for name,items,expected in cases:
        c=contract(expected)
        entry={"field":field,"case":name}
        for label,convert in [("baseline",m.Converter.items_to_messages),("candidate",candidate)]:
            msgs=convert(items,model="deepseek-reasoner")
            entry[label]=review(c,msgs)
        rows.append(entry)
print(json.dumps({"source_sha256":PIN,"sdk":"0.28.0","model_called":False,"cases":rows},indent=2))
