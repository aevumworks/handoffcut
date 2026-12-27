"""One-command local demonstration of selected tool/terminal evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def synthetic_plan(count):
    args = ['{"query":"图"}', '{"query":"图"}']
    calls = [{"choice": i, "tool": 0, "id": f"call_{i}", "name": "lookup",
              "arguments_sha256": digest(args[i])} for i in range(count)]
    raw = [{"kind": "delta", "choice": i, "tool": 0, "id": f"call_{i}",
            "name": "lookup", "fragment": args[i]} for i in range(count)]
    finishes = [{"kind": "finish", "choice": i, "reason": "tool_calls"} for i in range(count)]
    return {"choices": list(range(count)), "calls": calls}, raw, finishes, args


def run():
    with TemporaryDirectory(prefix="tool-handoff-demo-") as tmp:
        root = Path(tmp)
        a, b = root / "approved.json", root / "observed.json"
        results = []

        def verify(name, command, contract, observation, expected, whole=None):
            pin_flag = "--require-plan-sha256" if command == "tool_terminal_receipt.py" else "--require-contract-sha256"
            a.write_text(json.dumps(contract, ensure_ascii=False), encoding="utf-8")
            pin = hashlib.sha256(a.read_bytes()).hexdigest()
            b.write_text(json.dumps(observation, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", "-B", str(ROOT / command), str(a), str(b), pin_flag, pin],
                capture_output=True, timeout=15)
            if proc.returncode != expected:
                raise RuntimeError(f"{name}: expected exit {expected}, got {proc.returncode}")
            report = json.loads(proc.stdout)
            if command == "tool_terminal_receipt.py":
                result = {"case": name, "gate": "terminal", "exit": expected,
                          "raw_matches": report["raw_owner"]["matched"],
                          "terminal_matches": report["matched"]}
            else:
                if report["whole_stream_matches"] != whole:
                    raise RuntimeError(f"{name}: unexpected whole-stream receipt")
                result = {"case": name, "gate": "selected", "exit": expected,
                          "selected_matches": report["selected_matches"],
                          "whole_stream_matches": report["whole_stream_matches"]}
                if report["dispatch_authorized"]:
                    raise RuntimeError("receipt must never authorize dispatch")
            results.append(result)

        plan, raw, finishes, args = synthetic_plan(1)
        done = {"tool": 0, "name": "lookup", "arguments": args[0]}
        for name, events, expected in [
            ("complete-terminal", [done], 0),
            ("premature-terminal", [{**done, "arguments": '{"query":'}], 1),
            ("duplicate-terminal", [done, done], 1),
            ("missing-terminal", [], 1),
        ]:
            verify(name, "tool_terminal_receipt.py", plan,
                   {"lifecycle": "iteration_returned", "raw": raw + finishes, "done": events}, expected)

        plan, raw, finishes, args = synthetic_plan(2)
        contract = {"selected_choice": 0, "plan": plan}
        for name, events, expected, whole in [
            ("both-finished", raw + finishes, 0, True),
            ("selected-only-finished", raw + finishes[:1], 0, False),
            ("sibling-only-finished", raw + finishes[1:], 1, False),
            ("duplicate-selected-id", [raw[0], {**raw[1], "id": "call_0"}] + finishes, 1, False),
            ("wrong-selected-args", [{**raw[0], "fragment": "wrong"}, raw[1]] + finishes, 1, False),
        ]:
            verify(name, "selected_tool_receipt.py", contract,
                   {"lifecycle": "iteration_returned", "raw": events}, expected, whole)
        return {"cases": results, "fictional_observations": True, "live_requests": 0,
                "dispatch_authorized": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()
    result = run()
    if options.json:
        print(json.dumps(result, sort_keys=True, indent=2))
    else:
        print("Fictional receipts; no SDK, network or tool dispatch.")
        for row in result["cases"]:
            details = ", ".join(f"{name}={str(value).lower()}" for name, value in row.items()
                                if name not in ("case", "gate", "exit"))
            print(f"{row['case']}: exit {row['exit']} ({details})")
        print("All nine CLI observations matched their expected outcomes.")
