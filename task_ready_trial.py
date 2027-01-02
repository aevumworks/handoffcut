"""Run the dependency-free demonstration against the pinned observed results."""
import json
from pathlib import Path
from task_ready_acceptance_native import native

def main():
    expected=json.loads(Path(__file__).with_name("task-ready-acceptance-observed.json").read_bytes())
    actual=native()
    if actual!=expected:raise RuntimeError("acceptance observations changed")
    return {"comparisons":len(actual["records"]),"accepted":sum(r["accepted"] for r in actual["records"]),
            "rejected":sum(not r["accepted"] for r in actual["records"]),
            "source_unchanged":actual["source_unchanged"],"dispatch":actual["dispatch"]}
if __name__=="__main__":print(json.dumps(main(),sort_keys=True))
