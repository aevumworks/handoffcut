"""Require exact receiver proof, not late GC success or consumer exit."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from async_release_receipt import review
report=json.loads(Path(__file__).with_name("openai-async-stream-release-observed.json").read_text())
good=["context","explicit","terminal","cancel_read","cancel_read_context","cancel_downstream_context","context_aclosing_break","finally_wrapper"]
bad=["abandoned_wrapper","cancel_downstream","context_break_retained"]
assert review(report,good)=={"matched":True,"checked":8,"failures":[]}
r=review(report,bad);assert not r["matched"] and len(r["failures"])==9
assert review(report,["not_observed"])["failures"]==[{"mode":"not_observed","reason":"missing"}]
row={"mode":"x","first_socket_disconnected_before_probe":True,"probe_before_gc":"ok","accepted_requests_before_gc":True}
assert not review({"results":[row]},["x"])["matched"]
for rows,modes in [([row,row],["x"]),([row],["x","x"]),([],[])]:
    try:review({"results":rows},modes)
    except ValueError:pass
    else:raise AssertionError("malformed evidence accepted")
print("8 positive, 3 negative, missing, malformed count and roster controls passed")
