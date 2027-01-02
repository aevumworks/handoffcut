"""Strict JSON value comparison for a pinned intended task and fresh read."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from decimal import Decimal


def kind(v):
    if v is None:
        return "null"
    if type(v) is bool:
        return "boolean"
    if type(v) in (int, float, Decimal):
        if (type(v) is float and not math.isfinite(v)) or (type(v) is Decimal and not v.is_finite()):
            raise ValueError("non-finite number")
        return "number"
    if type(v) is str:
        return "string"
    if type(v) is list:
        return "array"
    if type(v) is dict and all(type(k) is str for k in v):
        return "object"
    raise ValueError("not a JSON value")


def differences(wanted, actual, path=()):
    a, b = kind(wanted), kind(actual)
    if a != b:
        return [(path, a, b)]
    if a == "object":
        out = []
        for key in sorted(wanted.keys() | actual.keys()):
            if key not in wanted or key not in actual:
                out.append((path + (key,), "missing" if key not in wanted else kind(wanted[key]),
                            "missing" if key not in actual else kind(actual[key])))
            else:
                out.extend(differences(wanted[key], actual[key], path + (key,)))
        return out
    if a == "array":
        if len(wanted) != len(actual):
            return [(path, f"length:{len(wanted)}", f"length:{len(actual)}")]
        return [d for i, (x, y) in enumerate(zip(wanted, actual))
                for d in differences(x, y, path + (i,))]
    return [] if wanted == actual else [(path, a, "different value")]


def load(path, digest=None):
    raw = Path(path).read_bytes()
    if digest is not None and hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("approved plan digest mismatch")
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k] = v
        return out
    def bad(s):
        raise ValueError("non-finite JSON constant")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad, parse_float=Decimal)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("approved")
    p.add_argument("readback")
    p.add_argument("--sha256", required=True)
    a = p.parse_args()
    diff = differences(load(a.approved, a.sha256), load(a.readback))
    print(json.dumps({"accepted": not diff, "differences": diff}, ensure_ascii=False))
    return int(bool(diff))


if __name__ == "__main__":
    raise SystemExit(main())
