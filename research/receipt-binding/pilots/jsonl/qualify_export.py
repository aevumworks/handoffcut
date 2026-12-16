"""External checker for the closed JSONL development fixture, not a certificate API."""
import argparse
from collections import Counter
import json
from pathlib import Path

from oracle import census

AUTHORITIES = ("iris", "ochre")
OPERATION = "poster-run-17"


def exact_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key: " + key)
        result[key] = value
    return result


def read_export(path):
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=exact_json)


def qualify(root, path, **contract):
    return qualify_view(root, read_export(path), **contract)


def qualify_view(root, view, *, cutoff, scope=AUTHORITIES, history="full", replay=False):
    if (type(cutoff) is not int or cutoff < 0 or not scope or
            any(x not in AUTHORITIES for x in scope) or len(set(scope)) != len(scope) or
            history not in ("full", "latest-only") or type(replay) is not bool):
        raise ValueError("invalid independently declared envelope")
    if (not isinstance(view, dict) or set(view) !=
            {"operation", "through", "scope", "history", "records"} or
            view["operation"] != OPERATION or type(view["through"]) is not int or
            view["through"] != cutoff or view["scope"] != sorted(scope) or
            view["history"] != history or not isinstance(view["records"], list)):
        raise ValueError("view does not match the independently declared envelope")

    physical = census(root, cutoff)
    tags = {(authority, eid): version for authority, eid, version in physical.get("versions", [])}
    cuts = {cutoff: {tuple(x) for x in physical["effect_ids"]}}
    def actual_at(tick):
        if tick < 0:
            return set()
        if tick not in cuts:
            cuts[tick] = {tuple(x) for x in census(root, tick)["effect_ids"]}
        return cuts[tick]

    expected = {x for x in actual_at(cutoff) if x[0] in scope}
    observed = {}
    counts = Counter()
    for row in view["records"]:
        if not isinstance(row, dict) or set(row) not in (
                {"effect_id", "committed_at"}, {"effect_id", "committed_at", "version"}):
            raise ValueError("malformed receipt")
        identity = row["effect_id"]
        tick = row["committed_at"]
        if (not isinstance(identity, list) or len(identity) != 2 or
                any(not isinstance(x, str) or not x for x in identity) or
                type(tick) is not int or not 0 <= tick <= cutoff):
            raise ValueError("malformed identity or receipt timing")
        key = tuple(identity)
        if key not in expected or key not in (actual_at(tick) - actual_at(tick - 1)):
            raise ValueError("receipt not supported by physical truth at claimed tick")
        if ("version" in row) != (key in tags) or row.get("version") != tags.get(key):
            raise ValueError("receipt version does not match physical effect")
        observed[key] = tick
        counts[key] += 1

    if any(n != (2 if replay else 1) for n in counts.values()):
        raise ValueError("row multiplicity disagrees with the independently declared replay rule")

    tied = []
    if history == "full":
        if observed.keys() != expected:
            raise ValueError("claimed included history omits physical effects")
    else:
        for authority in scope:
            known = {x for x in expected if x[0] == authority}
            presented = [(key, tick) for key, tick in observed.items() if key[0] == authority]
            if len(presented) != bool(known):
                raise ValueError("latest-only view must have one effect per nonempty authority")
            if presented:
                _, tick = presented[0]
                if not known <= actual_at(tick):
                    raise ValueError("latest-only view exposes an older tick")
                if len(known & (actual_at(tick) - actual_at(tick-1))) > 1:
                    tied.append(authority)

    return {"checked_distinct": len(observed), "checked_rows": len(view["records"]),
            "covers_full_history": history == "full" and set(scope) == set(AUTHORITIES),
            "latest_tie_order_not_checked": sorted(tied)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    p.add_argument("export")
    p.add_argument("cutoff", type=int)
    p.add_argument("--scope", nargs="+", choices=AUTHORITIES, default=AUTHORITIES)
    p.add_argument("--history", choices=("full", "latest-only"), default="full")
    p.add_argument("--replay", action="store_true")
    args = p.parse_args()
    try:
        report = qualify(args.root, args.export, cutoff=args.cutoff,
                         scope=args.scope, history=args.history, replay=args.replay)
    except (OSError, ValueError, KeyError, TypeError) as e:
        p.exit(2, "not qualified: " + str(e) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()

