"""Render and independently read back the actual local export JSON evidence."""
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from chat_audit_markdown import render,verify,DECODER,turn_slices
observations=[]
for row in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")):
    raw=row["json_text"].encode("utf-8");pin=hashlib.sha256(raw).hexdigest()
    md=render(raw,pin)
    blocks=md.decode("utf-8").split("```json\n")[1:]
    values=[DECODER.decode(block.split("\n```\n")[0]) for block in blocks]
    source=[DECODER.decode(s) for s in turn_slices(raw,pin)]
    receipt=verify(raw,pin,md)
    if values!=source or not receipt["matched"]:raise ValueError("audit export diverged")
    observations.append({"case":row["case"],"turns":len(values),"exact_parsed_turns":True})
if len(observations)!=6:raise ValueError("missing native case")
print(json.dumps({"cases":observations},sort_keys=True,indent=2))
