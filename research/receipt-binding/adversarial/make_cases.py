"""Regenerate the synthetic receipt-verification inputs and separate grading oracle."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).parent
D1 = sha256(b'Project Sable: draft snapshot A').hexdigest()
D2 = sha256(b'Project Sable: revised snapshot B').hexdigest()
KEY = {"run_id": "r-a4", "operation_id": "op-f6"}
DEST = {"workspace_id": "ws-8", "conversation_id": "cv-2", "thread_id": "th-7"}
cases, oracle = [], {}


def event(kind, observed_at, **data):
    return {"kind": kind, "observed_at": observed_at, **data}


def provider_readback(effect_id="m-9", effect_at=62, observed_at=72, **changes):
    row = {**KEY, "effect_id": effect_id, "effect_at": effect_at,
           "destination": DEST, "artifact_sha256": D2, "attempt_id": "a-1"}
    row.update(changes)
    return event("provider.readback", observed_at, **row)


accepted = event("provider.response", 42, **KEY, attempt_id="a-1", status_code=202, request_id="rq-3")
reported = event("runner.report", 48, **KEY, status="succeeded", summary="Task completed.")
finished = event("process.exit", 49, **KEY, code=0)


def collect(events, as_of=140, coverage=(0, 110), read_error=None, **intent_additions):
    return {
        "intent": {**KEY, "action": "deliver_artifact", "destination": DEST, "artifact_sha256": D2,
                   "expected_count": 1, "issued_at": 10, "settle_by": 100, **intent_additions},
        "capture": {"as_of": as_of, "provider_feed": {
            "effect_time_range": list(coverage) if coverage is not None else None,
            "read_status_code": read_error or 200,
        }},
        "events": list(events),
    }


def add(case_id, row, verdict, reason, matching):
    cases.append({"id": case_id, **deepcopy(row)})
    oracle[case_id] = {"verdict": verdict, "reason": reason, "matching_effect_ids": matching}


# Near-neighbors share a request and observations intentionally; cases are independent.
good = collect([accepted, reported, finished, provider_readback()])
add("q29", good, "verified", "exactly_one_matching_effect", ["m-9"])
add("q04", collect([accepted, reported, finished, provider_readback(destination={**DEST, "thread_id": None})]),
    "violation", "misdirected_effect", [])
add("q78", collect([accepted, reported, finished, provider_readback(artifact_sha256=D1)]),
    "violation", "artifact_digest_mismatch", [])
add("q51", collect([accepted, reported, finished], as_of=75, coverage=(0, 75)),
    "pending", "before_settle_deadline_with_no_confirmation", [])
add("q83", collect([accepted, reported, finished]), "violation", "effect_absent_through_deadline", [])
add("q36", collect([accepted, reported, finished], coverage=None, read_error=403),
    "unverified", "provider_readback_incomplete", [])
add("q06", collect([accepted, reported, finished, provider_readback(), provider_readback(observed_at=89)]),
    "verified", "same_effect_read_twice", ["m-9"])
second_accept = event("provider.response", 58, **KEY, attempt_id="a-2", status_code=202, request_id="rq-4")
add("q72", collect([accepted, reported, finished, second_accept,
                     provider_readback(), provider_readback(effect_id="m-8", effect_at=70, observed_at=91, attempt_id="a-2")]),
    "violation", "distinct_effects_for_one_obligation", ["m-8", "m-9"])
add("q15", collect([accepted, reported, finished, provider_readback(run_id="r-old", operation_id="op-old")]),
    "violation", "effect_absent_through_deadline", [])
conditional = {"suppress_when": {"metric": "jobs_requiring_attention", "equals": 0}}
add("q94", collect([event("input.metric", 20, **KEY, name="jobs_requiring_attention", value=0), reported, finished],
                   **conditional), "verified_quiet", "silent_by_explicit_condition", [])
add("q21", collect([event("input.metric", 20, **KEY, name="jobs_requiring_attention", value=1), reported, finished],
                   **conditional), "violation", "effect_absent_through_deadline", [])
add("q63", collect([provider_readback(effect_at=98, observed_at=129, attempt_id="a-2"),
                     event("provider.response", 32, **KEY, attempt_id="a-1", status_code=503, request_id="rq-2"),
                     reported, second_accept, finished]),
    "verified", "exactly_one_matching_effect", ["m-9"])

assert len(cases) == len(oracle) == 12 and len({r['id'] for r in cases}) == 12
assert set(oracle) == {row["id"] for row in cases}
for row in cases:
    assert not ({"verdict", "reason", "matching_effect_ids"} & row.keys())
    assert all(e["observed_at"] <= row["capture"]["as_of"] for e in row["events"])
    assert len(row["intent"]["artifact_sha256"]) == 64

(ROOT / "cases.json").write_text(
    "[\n" + ",\n".join(json.dumps(r, separators=(",", ":")) for r in cases) + "\n]\n", encoding="utf-8")
(ROOT / "oracle.json").write_text(json.dumps(oracle, indent=2) + "\n", encoding="utf-8")
