"""Independent policy: first failure/cancellation after all initial slots start."""
import copy
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from upload_lifecycle_receipt import review
root = Path(__file__).parent
report = json.loads((root/"openai-upload-lifecycle-observed.json").read_text())
contract = json.loads((root/"upload-lifecycle-contract.json").read_text())
assert review(report, contract)=={"matched":True,"checked":9,"failures":[]}
base = {name.replace("candidate","baseline"):expect for name,expect in contract.items()}
result=review(report,base)
assert not result["matched"] and len(result["failures"])==9
assert {f["reason"] for f in result["failures"]}=={"admitted","post_return_admission","all_admitted_settled_before_return"}
changed = copy.deepcopy(report)
next(r for r in changed["results"] if r["mode"]=="candidate-success-1")["batch_count"]=True
assert not review(changed,contract)["matched"]
missing=copy.deepcopy(report)
missing["results"]=[r for r in missing["results"] if r["mode"]!="candidate-success-1"]
assert review(missing,contract)["failures"]==[{"mode":"candidate-success-1","reason":"missing"}]
try: review({"results":report["results"]+[report["results"][0]]},contract)
except ValueError: pass
else: raise AssertionError("duplicate case accepted")
print("9 candidate controls, 3 baseline failures, 6 baseline controls, malformed and missing evidence checked")
