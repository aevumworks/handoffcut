import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tool_extension_receipt import review
data=json.loads(Path(sys.argv[1]).read_text())
assert data["sdk"]=="5.12.0" and not data["model_called"] and data["jar_sha256"]=="db5f286f1d0e1526d1dc631025afbff860ff9751f1a5b12edf7de890f2bce0f2"
rows=[]
for c in data["cases"]:
    try:r=review(c["chunks"],c["final"])
    except ValueError:r={"matched":None,"reason":"ambiguous_or_incomplete_source"}
    rows.append({"case":c["case"],"receipt":r})
assert len(rows)==8 and sum(r["receipt"]["matched"] is True for r in rows)==1 and sum(r["receipt"]["matched"] is None for r in rows)==1
print(json.dumps({"sdk":data["sdk"],"jar_sha256":data["jar_sha256"],"model_called":False,"cases":rows},indent=2,sort_keys=True))
