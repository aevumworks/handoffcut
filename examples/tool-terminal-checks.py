"""Dependency-free negative controls for the single-choice terminal receipt."""
import json
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tool_owner_receipt import digest
from tool_terminal_receipt import terminal_review

a = '{"x":1}'
b = '{"x":2}'
plan = {"choices": [0], "calls": [
    {"choice": 0, "tool": i, "id": f"call_{i}", "name": "lookup", "arguments_sha256": digest(value)}
    for i, value in enumerate((a, b))
]}
raw = [{"kind": "delta", "choice": 0, "tool": i, "id": f"call_{i}", "name": "lookup", "fragment": value}
       for i, value in enumerate((a, b))]
raw.append({"kind": "finish", "choice": 0, "reason": "tool_calls"})
done = [{"tool": i, "name": "lookup", "arguments": value} for i, value in enumerate((a, b))]
observation = {"lifecycle": "iteration_returned", "raw": raw, "done": done}
assert terminal_review(plan, observation)["matched"]

cases = [
    ("early", {**observation, "done": [{**done[0], "arguments": '{"x":'}, done[1]]}, "done_arguments_mismatch"),
    ("duplicate", {**observation, "done": done + [done[0]]}, "duplicate_done"),
    ("missing", {**observation, "done": done[:1]}, "missing_done"),
    ("unexpected", {**observation, "done": done + [{**done[1], "tool": 2}]}, "unexpected_done"),
    ("wrong-name", {**observation, "done": [{**done[0], "name": "other"}, done[1]]}, "done_name_mismatch"),
    ("abort", {**observation, "lifecycle": "aborted"}, "iteration_not_returned"),
]
for name, candidate, problem in cases:
    report = terminal_review(plan, candidate)
    assert not report["matched"] and report["problems"][problem], name
    assert report["raw_owner"]["matched"], name
badraw = {**observation, "raw": raw[:-1]}
assert not terminal_review(plan, badraw)["matched"]
try:
    terminal_review({**plan, "choices": [0, 1]}, observation)
except ValueError:
    pass
else:
    raise AssertionError("unscoped multi-choice events accepted")

with TemporaryDirectory() as tmp:
    p, o = Path(tmp) / "approved.json", Path(tmp) / "observed.json"
    p.write_text(json.dumps(plan), encoding="utf-8")
    pin = hashlib.sha256(p.read_bytes()).hexdigest()
    def cli(candidate, expected, supplied=pin):
        o.write_text(json.dumps(candidate), encoding="utf-8")
        result = subprocess.run([sys.executable, "-S", "-B", str(ROOT / "tool_terminal_receipt.py"),
                                 str(p), str(o), "--require-plan-sha256", supplied],
                                capture_output=True, timeout=10)
        assert result.returncode == expected, result.stderr
        if expected < 2:
            decoded = json.loads(result.stdout)
            assert decoded["matched"] == (expected == 0)
            assert a.encode() not in result.stdout and b.encode() not in result.stdout
    cli(observation, 0)
    for _, candidate, _ in cases:
        cli(candidate, 1)
    cli(badraw, 1)
    cli(observation, 2, "0" * 64)
    cli({**observation, "done": [{**done[0], "choice": 0}]}, 2)
print("Single-choice SDK terminal receipt: 10 CLI cases; independent owner and done checks.")
