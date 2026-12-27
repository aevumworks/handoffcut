"""Offline negative controls for explicitly selected raw choice evidence."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tool_owner_receipt import digest
from selected_tool_receipt import selected_review

args = '{"x":1}'
plan = {"choices": [0, 1], "calls": [
    {"choice": i, "tool": 0, "id": f"call_{i}", "name": "lookup", "arguments_sha256": digest(args)}
    for i in (0, 1)
]}
contract = {"selected_choice": 0, "plan": plan}
raw = [{"kind": "delta", "choice": i, "tool": 0, "id": f"call_{i}", "name": "lookup", "fragment": args}
       for i in (0, 1)]
f0 = {"kind": "finish", "choice": 0, "reason": "tool_calls"}
f1 = {**f0, "choice": 1}
def obs(e, lifecycle="iteration_returned"):
    return {"raw": e, "lifecycle": lifecycle}

cases = [
    (obs(raw + [f0, f1]), True, True),
    (obs(raw + [f0]), True, False),
    (obs(raw + [f1]), False, False),
    (obs(raw + [f0, f1], "aborted"), False, False),
    (obs([raw[0], {**raw[1], "id": "call_0"}, f0, f1]), False, False),
    (obs([{**raw[0], "id": "call_1"}, {**raw[1], "id": "call_0"}, f0, f1]), False, False),
    (obs(raw + [{**f0, "reason": "length"}, f1]), False, False),
    (obs(raw + [f0, f1, {**raw[0], "id": None, "name": None, "fragment": " "}]), False, False),
    (obs(raw + [f0, f1, {**f1, "choice": 2}]), False, False),
    (obs([raw[0], {**raw[1], "fragment": "wrong"}, f0, f1]), True, False),
]
for observed, selected, whole in cases:
    r = selected_review(contract, observed)
    assert (r["selected_matches"], r["whole_stream_matches"]) == (selected, whole)
    assert r["dispatch_authorized"] is False
assert selected_review({**contract, "selected_choice": 1}, obs(raw + [f1]))["selected_matches"]

with TemporaryDirectory() as tmp:
    c, o = Path(tmp) / "contract.json", Path(tmp) / "observed.json"
    c.write_text(json.dumps(contract), encoding="utf8")
    pin = hashlib.sha256(c.read_bytes()).hexdigest()
    def cli(observed, expected, supplied=pin):
        o.write_text(json.dumps(observed), encoding="utf8")
        r = subprocess.run([sys.executable, "-S", "-B", str(ROOT / "selected_tool_receipt.py"),
                            str(c), str(o), "--require-contract-sha256", supplied],
                           capture_output=True, timeout=10)
        assert r.returncode == expected, r.stderr
        if expected < 2:
            assert json.loads(r.stdout)["selected_matches"] == (expected == 0)
            assert b"call_0" not in r.stdout and args.encode() not in r.stdout
    for observed, selected, whole in cases:
        cli(observed, int(not selected))
    cli(cases[0][0], 2, "0" * 64)
    cli(obs(raw + [f0, {"kind": "finish", "choice": 1}]), 2)
print("Selected-choice receipt: 12 CLI cases and selected-choice reversal.")
