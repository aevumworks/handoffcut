"""Separate a preselected choice's raw receipt from whole-stream completeness."""
import argparse
import hashlib
import json
from pathlib import Path

from tool_owner_receipt import index, parse, read, read_bytes, review


def selected_review(contract, observation):
    if not isinstance(contract, dict) or set(contract) != {"selected_choice", "plan"}:
        raise ValueError("contract must explicitly pin the selected choice")
    selected = index(contract["selected_choice"])
    plan = contract["plan"]
    if not isinstance(observation, dict) or set(observation) != {"lifecycle", "raw"}:
        raise ValueError("invalid observation")
    if observation["lifecycle"] not in ("iteration_returned", "aborted"):
        raise ValueError("unknown lifecycle")
    events = observation["raw"]
    whole = review(plan, events)  # validate all records, even non-selected choices
    if selected not in plan["choices"]:
        raise ValueError("selected choice not approved")
    wanted = [row for row in plan["calls"] if row["choice"] == selected]
    own = review({"choices": [selected], "calls": wanted},
                 [e for e in events if e["choice"] == selected])
    selected_ids = {r["id"] for r in wanted}
    cross_choice_ids = sum(e["kind"] == "delta" and e["choice"] != selected
                           and e["id"] in selected_ids for e in events)
    returned = observation["lifecycle"] == "iteration_returned"
    # A conflicting identity or unexpected choice makes the selected
    # scope untrustworthy. Aborted observation is not a complete receipt.
    selection_matches = (returned and own["matched"] and not cross_choice_ids
                         and not whole["problems"].get("unexpected_choice"))
    return {"selected_choice": selected, "selected_matches": selection_matches,
            "whole_stream_matches": returned and whole["matched"],
            "selected_raw": own, "whole_raw": whole,
            "cross_choice_selected_id_conflicts": cross_choice_ids,
            "iteration_returned": returned, "dispatch_authorized": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("observation", type=Path)
    p.add_argument("--require-contract-sha256", required=True)
    args = p.parse_args()
    try:
        raw = read_bytes(args.approved)
        pin = hashlib.sha256(raw).hexdigest()
        if pin != args.require_contract_sha256:
            raise ValueError("contract pin mismatch")
        result = selected_review(parse(raw), read(args.observation))
        result["contract_sha256"] = pin
    except (OSError, ValueError, UnicodeError, RecursionError):
        p.exit(2, "selected tool receipt unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["selected_matches"])


if __name__ == "__main__":
    raise SystemExit(main())
