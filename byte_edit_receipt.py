"""Read-only receipt for independently approved literal byte replacements."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES = 1024 * 1024
MAX_PLAN = 4 * MAX_BYTES + 128 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decode_hex(value):
    if type(value) is not str or len(value) > 2 * MAX_BYTES or not re.fullmatch(r"(?:[0-9a-f]{2})*", value):
        raise ValueError("canonical lower-case byte hex required")
    return bytes.fromhex(value)


def review(source, plan, delivered):
    if type(source) is not bytes or type(delivered) is not bytes or max(len(source), len(delivered)) > MAX_BYTES:
        raise ValueError("bounded source and delivery")
    if type(plan) is not dict or set(plan) != {"source_sha256", "edits"}:
        raise ValueError("explicit edit plan required")
    if plan["source_sha256"] != digest(source):
        raise ValueError("source pin mismatch")
    edits = plan["edits"]
    if type(edits) is not list or not 1 <= len(edits) <= 1024:
        raise ValueError("bounded edit roster")
    cursor = 0
    last_offset = -1
    expected_size = len(source)
    total_bytes = 0
    mismatches = []
    parts = []
    for index, edit in enumerate(edits):
        if type(edit) is not dict or set(edit) != {"offset", "old_hex", "new_hex"}:
            raise ValueError("explicit byte offset, old and new values")
        offset = edit["offset"]
        old, new = decode_hex(edit["old_hex"]), decode_hex(edit["new_hex"])
        total_bytes += len(old) + len(new)
        if total_bytes > 2 * MAX_BYTES:
            raise ValueError("edit byte budget")
        if (type(offset) is not int or not cursor <= offset <= len(source)
                or offset <= last_offset or offset + len(old) > len(source)
                or old == new):
            raise ValueError("ordered distinct non-overlapping original coordinates")
        if source[offset:offset + len(old)] != old:
            mismatches.append(index)
        parts.extend((source[cursor:offset], new))
        cursor = offset + len(old)
        last_offset = offset
        expected_size += len(new) - len(old)
    if not 0 <= expected_size <= MAX_BYTES:
        raise ValueError("expected output byte budget")
    if mismatches:
        return {"matched": False, "old_bytes_match": False, "old_mismatch_indices": mismatches,
                "delivery_matches": None, "expected_sha256": None, "delivered_sha256": digest(delivered)}
    parts.append(source[cursor:])
    expected = b"".join(parts)
    assert len(expected) == expected_size
    matched = expected == delivered
    return {"matched": matched, "old_bytes_match": True, "old_mismatch_indices": [],
            "delivery_matches": matched, "expected_sha256": digest(expected),
            "delivered_sha256": digest(delivered)}


def read(path, limit):
    with Path(path).open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("file byte budget")
    return raw


def unique(pairs):
    d = {}
    for key, value in pairs:
        if key in d:
            raise ValueError("duplicate member")
        d[key] = value
    return d


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("delivered", type=Path)
    p.add_argument("--require-plan-sha256", required=True)
    a = p.parse_args()
    try:
        raw = read(a.plan, MAX_PLAN)
        if digest(raw) != a.require_plan_sha256:
            raise ValueError("plan pin")
        result = review(read(a.source, MAX_BYTES), json.loads(raw.decode("utf-8"), object_pairs_hook=unique),
                        read(a.delivered, MAX_BYTES))
    except (OSError, ValueError, TypeError, RecursionError):
        print(json.dumps({"status": "unavailable"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
