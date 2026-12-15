"""Strict agreement for two evidence views over a predeclared case grid."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

VALUES = ("yes", "no", "unknown")
FAILURES = ("timeout", "invalid_evidence", "error")
KEY = ("case", "view", "property")


def strict_dict(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON member: " + key)
        result[key] = value
    return result


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=strict_dict)


def key_of(row):
    if not isinstance(row, dict):
        return None
    values = tuple(row.get(field) for field in KEY)
    return values if all(isinstance(v, str) and v for v in values) else None


def manifest_keys(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("manifest must be a nonempty list")
    keys = [key_of(row) for row in rows]
    if any(key is None or set(row) != set(KEY) for key, row in zip(keys, rows)):
        raise ValueError("malformed manifest key")
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate manifest key")
    return keys


def index(rows, expected):
    if not isinstance(rows, list):
        raise ValueError("transport predictions must be a list")
    expected = set(expected)
    found, extras = defaultdict(list), Counter()
    for row in rows:
        key = key_of(row)
        if key is None:
            extras["unkeyed"] += 1
        elif key not in expected:
            extras["unscheduled"] += 1
        else:
            found[key].append(row)
    return found, dict(extras)


def classify(rows):
    if not rows:
        return "missing", None
    if len(rows) != 1:
        return "duplicate", None
    row = rows[0]
    if set(row) == {*KEY, "status"} and row["status"] in FAILURES:
        return row["status"], None
    if (set(row) == {*KEY, "status", "value"} and row["status"] == "ok"
            and row["value"] in VALUES):
        return "valid", row["value"]
    return "malformed", None


def rate(n, d):
    return n / d if d else None


def compare(manifest, left, right):
    keys = manifest_keys(manifest)
    li, le = index(left, keys)
    ri, re = index(right, keys)
    table = {a: {b: 0 for b in VALUES} for a in VALUES}
    ls, rs = Counter(), Counter()
    nonpaired = []
    for key in keys:
        lstatus, lv = classify(li[key])
        rstatus, rv = classify(ri[key])
        ls[lstatus] += 1
        rs[rstatus] += 1
        if lstatus == rstatus == "valid":
            table[lv][rv] += 1
        else:
            nonpaired.append({**dict(zip(KEY, key)), "left": lstatus, "right": rstatus})
    paired = sum(sum(row.values()) for row in table.values())
    diagonal = sum(table[k][k] for k in VALUES)
    decisive = sum(table[a][b] for a in VALUES[:2] for b in VALUES[:2])
    decisive_agree = table["yes"]["yes"] + table["no"]["no"]
    return dict(scheduled=len(keys), paired_valid=paired, jointly_decisive=decisive,
                both_unknown=table["unknown"]["unknown"], agreement=rate(diagonal, paired),
                decisive_agreement=rate(decisive_agree, decisive),
                decisive_coverage=rate(decisive, len(keys)), table=table,
                left=dict(ls), right=dict(rs), left_extra=le, right_extra=re,
                unscorable=nonpaired)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("left")
    parser.add_argument("right")
    args = parser.parse_args()
    try:
        result = compare(*(read_json(path) for path in (args.manifest, args.left, args.right)))
    except (OSError, ValueError) as e:
        parser.exit(2, "invalid input: " + str(e) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return bool(result["unscorable"] or result["left_extra"] or result["right_extra"])


if __name__ == "__main__":
    raise SystemExit(main())

