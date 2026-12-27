"""Review one choice's recorded SDK argument-done events against approved calls."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tool_owner_receipt import LIMIT, digest, index, parse, read, read_bytes, review, text


def terminal_review(plan, observation):
    # The SDK helper's done event exposes a tool index, not a choice index
    # or call ID. Never guess the owner of repeated indices across choices.
    if not isinstance(plan, dict) or plan.get("choices") != [0]:
        raise ValueError("only a single explicitly requested choice (0) is supported")
    if not isinstance(observation, dict) or set(observation) != {"lifecycle", "raw", "done"}:
        raise ValueError("invalid observation")
    if observation["lifecycle"] not in ("iteration_returned", "aborted"):
        raise ValueError("unknown lifecycle")
    owner = review(plan, observation["raw"])
    done = observation["done"]
    if not isinstance(done, list) or len(done) > 4096:
        raise ValueError("done event budget")

    wanted = {row["tool"]: row for row in plan["calls"]}
    counts = Counter()
    seen = Counter()
    total = 0
    for event in done:
        if not isinstance(event, dict) or set(event) != {"tool", "name", "arguments"}:
            raise ValueError("invalid done event")
        tool = index(event["tool"])
        name = text(event["name"], 256)
        arguments = text(event["arguments"], LIMIT)
        total += len(arguments.encode("utf-8"))
        if total > LIMIT:
            raise ValueError("done argument byte budget")
        seen[tool] += 1
        if tool not in wanted:
            counts["unexpected_done"] += 1
        else:
            if name != wanted[tool]["name"]:
                counts["done_name_mismatch"] += 1
            if digest(arguments) != wanted[tool]["arguments_sha256"]:
                counts["done_arguments_mismatch"] += 1
    counts["duplicate_done"] = sum(n - 1 for n in seen.values())
    counts["missing_done"] = len(wanted.keys() - seen.keys())
    if observation["lifecycle"] != "iteration_returned":
        counts["iteration_not_returned"] += 1
    problems = {k: v for k, v in sorted(counts.items()) if v}
    return {"matched": owner["matched"] and not problems, "raw_owner": owner,
            "done_count": len(done), "expected_done_count": len(wanted), "problems": problems}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved", type=Path)
    parser.add_argument("observation", type=Path)
    parser.add_argument("--require-plan-sha256", required=True)
    args = parser.parse_args()
    try:
        raw = read_bytes(args.approved)
        pin = hashlib.sha256(raw).hexdigest()
        if args.require_plan_sha256 != pin:
            raise ValueError("approved plan hash mismatch")
        result = terminal_review(parse(raw), read(args.observation))
        result["plan_sha256"] = pin
    except (OSError, ValueError, UnicodeError, RecursionError):
        parser.exit(2, "tool terminal receipt unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
