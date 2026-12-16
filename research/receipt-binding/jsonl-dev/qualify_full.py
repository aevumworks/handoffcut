"""Independently compare a full development JSONL report with its physical logs."""
from collections import Counter
from hashlib import sha256
import json

from oracle import census


def qualify_full(root, raw, cutoff, *, replay=False):
    if type(replay) is not bool:
        raise ValueError("replay must be boolean")
    target = census(root, cutoff)
    def unique_keys(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate observation key")
            out[key] = value
        return out

    if type(raw) is not bytes:
        raise ValueError("raw observation bytes required")
    report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    if (not isinstance(report, dict)
            or set(report) != {"operation", "through", "scope", "history", "records"}
            or report["operation"] != "poster-run-17"
            or type(report["through"]) is not int or report["through"] != cutoff
            or report["scope"] != ["iris", "ochre"] or report["history"] != "full"
            or not isinstance(report["records"], list)):
        raise ValueError("not a complete observation for the planned cut")
    observed = Counter()
    for row in report["records"]:
        if (not isinstance(row, dict)
                or set(row) != {"effect_id", "committed_at", "version"}
                or not isinstance(row["effect_id"], list)
                or len(row["effect_id"]) != 2
                or not all(isinstance(v, str) for v in row["effect_id"])
                or type(row["committed_at"]) is not int
                or row["version"] not in ("v1", "v2")):
            raise ValueError("invalid observation row")
        observed[(*row["effect_id"], row["committed_at"], row["version"])] += 1
    expected = Counter({tuple(r): 2 if replay else 1 for r in target["physical_records"]})
    if observed != expected:
        raise ValueError("export differs from independent physical census")
    return {"certified": True, "export_sha256": sha256(raw).hexdigest(),
            "effect_count": len(expected), "rows": sum(observed.values())}
