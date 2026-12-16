"""Development-only negative control: detect order leakage after masking.

Run from the receipt-binding folder: python3 -B masking_order.py
Uses the synthetic study generator; never run on held-out jobs.
"""
from collections import Counter, defaultdict
import json

from study import CLOSED, erase, worlds


MASKS = ("run", "destination", "version", "stage", "receipt")


def _sort_rows(view):
    # JSON includes null explicitly, handling both original and masked rows.
    return view._replace(records=tuple(sorted(view.records, key=json.dumps)))


def project(view, field, order):
    if order == "fixed":
        return erase(view, field)
    if order == "visible":
        return _sort_rows(erase(view, field))
    if order == "full-then-mask":
        return erase(_sort_rows(view), field)
    raise ValueError("unknown order control")


def report():
    base = [(w.truth() in CLOSED, w.observe()) for w in worlds()]
    result = {}
    for fld in MASKS:
        result[fld] = {}
        for order in ("fixed", "visible", "full-then-mask"):
            groups = defaultdict(Counter)
            for label, view in base:
                groups[project(view, fld, order)][label] += 1
            result[fld][order] = dict(
                signatures=len(groups),
                forced_errors=sum(min(c[True], c[False]) for c in groups.values()),
            )
    return dict(synthetic_views=len(base), masks=result)


def main():
    print(json.dumps(report(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
