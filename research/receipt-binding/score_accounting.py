"""Development-only accounting for already joined receipt judgments."""
from collections import Counter, defaultdict
from fractions import Fraction
import argparse
import json
import sys


OUTCOMES = ("delivered", "intentional_silence", "unmet", "unknown")
CLOSED = frozenset(OUTCOMES[:2])
FIELDS = {"id", "receiver", "certified", "truth", "prediction"}


def ratio(n, d):
    return None if d == 0 else str(Fraction(n, d))


def confirmation_bounds(grid):
    positives = sum(grid["delivered", p] for p in OUTCOMES)
    confirmed = grid["delivered", "delivered"]
    unknown_confirmed = grid["unknown", "delivered"]
    unknown_unconfirmed = sum(grid["unknown", p] for p in OUTCOMES if p != "delivered")
    lo_denom = positives + unknown_unconfirmed
    hi_denom = positives + unknown_confirmed
    return [
        ratio(confirmed, lo_denom) if lo_denom else ("1" if unknown_confirmed else None),
        ratio(confirmed + unknown_confirmed, hi_denom)
        if hi_denom else ("0" if unknown_unconfirmed else None),
    ], positives == 0


def summarize(rows):
    grid = Counter((r["truth"], r["prediction"]) for r in rows)
    qgrid = Counter((r["truth"], r["prediction"]) for r in rows if r["certified"])
    positives = sum(grid["delivered", p] for p in OUTCOMES)
    certified_positives = sum(qgrid["delivered", p] for p in OUTCOMES)
    confirmed = grid["delivered", "delivered"]
    certified_confirmed = qgrid["delivered", "delivered"]
    bounds, can_be_undefined = confirmation_bounds(grid)
    cert_bounds, cert_can_be_undefined = confirmation_bounds(qgrid)
    known_false = sum(grid[t, p] for p in CLOSED for t in OUTCOMES
                      if t != "unknown" and t != p)
    uncertain_close = sum(grid["unknown", p] for p in CLOSED)
    return {
        "rows": len(rows),
        "certified_rows": sum(r["certified"] for r in rows),
        "confusion": {t: {p: grid[t, p] for p in OUTCOMES} for t in OUTCOMES},
        "certified_confusion": {t: {p: qgrid[t, p] for p in OUTCOMES} for t in OUTCOMES},
        "known_positive_confirmations": confirmed,
        "certified_positive_confirmations": certified_confirmed,
        "known_positives": positives,
        "known_certified_positives": certified_positives,
        "known_confirmation_fraction": ratio(confirmed, positives),
        "certified_known_confirmation_fraction": ratio(certified_confirmed, certified_positives),
        "known_binary_false_closures": sum(grid["unmet", p] for p in CLOSED),
        "known_wrong_close_type": sum(grid[t, p] for t in CLOSED for p in CLOSED if t != p),
        "possible_semantic_false_closures": [known_false, known_false + uncertain_close],
        "possible_confirmation_fraction_if_defined": bounds,
        "confirmation_fraction_can_be_undefined": can_be_undefined,
        "possible_certified_confirmation_fraction_if_defined": cert_bounds,
        "certified_confirmation_fraction_can_be_undefined": cert_can_be_undefined,
    }


def account(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a nonempty JSON array")
    buckets = defaultdict(list)
    seen = set()
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict) or set(r) != FIELDS:
            raise ValueError(f"row {i}: unexpected or missing fields")
        if any(not isinstance(r[k], str) or not r[k].strip() for k in ("receiver", "id")):
            raise ValueError(f"row {i}: receiver and id must be nonblank strings")
        if type(r["certified"]) is not bool:
            raise ValueError(f"row {i}: certified must be boolean")
        if any(r[k] not in OUTCOMES for k in ("truth", "prediction")):
            raise ValueError(f"row {i}: invalid outcome")
        key = (r["receiver"], r["id"])
        if key in seen:
            raise ValueError(f"row {i}: repeated receiver/id")
        seen.add(key)
        buckets[r["receiver"]].append(r)
    return {receiver: summarize(group) for receiver, group in sorted(buckets.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="JSON array, or - for stdin")
    args = parser.parse_args()
    try:
        if args.file == "-":
            rows = json.load(sys.stdin)
        else:
            with open(args.file, encoding="utf-8") as stream:
                rows = json.load(stream)
        result = account(rows)
    except (ValueError, OSError) as e:
        parser.error(str(e))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
