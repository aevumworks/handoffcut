"""A local receipt for a declared must-deliver event queue contract."""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def receipt(required, events, complete):
    if (type(complete) is not bool or not isinstance(required, list) or
            not required or any(not isinstance(x, str) or not x for x in required)
            or len(set(required)) != len(required) or not isinstance(events, list)):
        raise ValueError("expected unique required IDs and a declared trace-coverage flag")
    expected = set(required)
    delivered, discarded = Counter(), Counter()
    unexpected, observer_settled = set(), set()
    for row in events:
        if (not isinstance(row, dict) or set(row) != {"id", "op", "actor"} or
                not isinstance(row["id"], str) or not row["id"] or
                row["op"] not in ("observe", "deliver", "discard") or
                row["actor"] not in ("observer", "consumer")):
            raise ValueError("invalid event record")
        ident, op, actor = row["id"], row["op"], row["actor"]
        if ident not in expected:
            unexpected.add(ident)
        if op != "observe" and actor == "observer":
            observer_settled.add(ident)
        if op == "deliver" and actor == "consumer":
            delivered[ident] += 1
        if op == "discard":
            discarded[ident] += 1
    repeated = sorted(ident for ident, count in delivered.items() if count > 1)
    missing = sorted(expected - set(delivered))
    known_failure = bool(repeated or discarded or unexpected or observer_settled)
    verdict = ("fail" if known_failure or (complete and missing)
               else "pass" if complete else "unknown")
    return {"verdict": verdict, "complete_declared": complete,
            "delivered": sorted(expected & set(delivered)), "not_observed_delivered": missing,
            "duplicate_deliveries": repeated, "recorded_discards": sorted(discarded),
            "unexpected": sorted(unexpected), "observer_settled": sorted(observer_settled)}


async def replay(destructive, observer_first):
    required = ["terminal-error", "end-of-turn"]
    queue = asyncio.Queue()
    for ident in required:
        queue.put_nowait(ident)
    events = []

    def drain(actor, op):
        while not queue.empty():
            events.append({"id": queue.get_nowait(), "op": op, "actor": actor})

    def observe():
        if destructive:
            drain("observer", "discard")
        else:
            for ident in required:
                events.append({"id": ident, "op": "observe", "actor": "observer"})

    if observer_first:
        observe()
        drain("consumer", "deliver")
    else:
        drain("consumer", "deliver")
        observe()
    return {"required": required, "events": events,
            "result": receipt(required, events, True)}


async def demo():
    return {f"{mode}_{order}": await replay(mode == "drain", order == "observer_first")
            for mode in ("drain", "observe")
            for order in ("observer_first", "consumer_first")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, help="local JSON with required, events, complete")
    args = parser.parse_args()
    if args.trace is None:
        print(json.dumps(asyncio.run(demo()), indent=2))
        return 0
    try:
        value = json.loads(args.trace.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
        if not isinstance(value, dict) or set(value) != {"required", "events", "complete"}:
            raise ValueError("invalid trace envelope")
        result = receipt(value["required"], value["events"], value["complete"])
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Cannot audit: {exc}\n")
    print(json.dumps(result, indent=2))
    return {"pass": 0, "fail": 1, "unknown": 2}[result["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
