"""Check pinned selected Gemini embedding-batch wire inputConfig, not dispatch authority."""
import argparse
import hashlib
import json
from itertools import zip_longest
from pathlib import Path
import re
import sys

SCHEMA = "handoffcut.embedding-batch-source.v1"
MAX_BYTES = 2 * 1024 * 1024


def unique(pairs):
    data = {}
    for k, v in pairs:
        if k in data:
            raise ValueError("duplicate JSON key")
        data[k] = v
    return data


def invalid(_):
    raise ValueError("nonfinite JSON constant")


def read(path, pin=None):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("bounded JSON capture required")
    sha = hashlib.sha256(raw).hexdigest()
    if pin is not None and sha != pin:
        raise ValueError("approved contract pin differs")
    return json.loads(raw.decode("utf8"), object_pairs_hook=unique, parse_constant=invalid), sha


def encoded(obj):
    # Canonical exact selected values; JSON integers, floats and bools
    # are distinct even when Python equality would merge them.
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False,
                      ensure_ascii=False).encode("utf8")


def _selected_chunks(value):
    # The normal inline wrapper has only these two literal keys. Encode
    # small consecutive subarrays using the same canonical encoder.
    if (type(value) is dict and set(value) == {"requests"}
            and type(value["requests"]) is dict
            and set(value["requests"]) == {"requests"}
            and type(value["requests"]["requests"]) is list):
        rows = value["requests"]["requests"]
        yield b'{"requests":{"requests":['
        for start in range(0, len(rows), 32):
            if start:
                yield b","
            yield encoded(rows[start:start+32])[1:-1]
        yield b"]}}"
    else:
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"),
                                   allow_nan=False, ensure_ascii=False)
        for fragment in encoder.iterencode(value):
            yield fragment.encode("utf8")


def _compare_selected(expected, observed):
    # Equal chunk sequences prove exact canonical byte equality; unequal
    # digests prove difference. If the byte stream was segmented differently
    # but the digests agree, fall back to exact complete-byte comparison.
    # Never accept mere digest equality and never stop validation on mismatch.
    approved_hash = hashlib.sha256()
    receiver_hash = hashlib.sha256()
    same = True
    for left, right in zip_longest(_selected_chunks(expected), _selected_chunks(observed)):
        if left is not None:
            approved_hash.update(left)
        if right is not None:
            receiver_hash.update(right)
        if left != right:
            same = False
    a, b = approved_hash.hexdigest(), receiver_hash.hexdigest()
    if not same and a == b:
        same = encoded(expected) == encoded(observed)
    return same, a, b


def source(value):
    if not isinstance(value, dict):
        raise ValueError("approved source must be an object")
    if set(value) == {"file_name"}:
        name = value["file_name"]
        if not isinstance(name, str) or not re.fullmatch(r"files/[A-Za-z0-9_-]{1,128}", name):
            raise ValueError("explicit ordinary file resource name required")
        return "file", 0
    if set(value) != {"requests"} or not isinstance(value["requests"], dict) or set(value["requests"]) != {"requests"}:
        raise ValueError("exactly one approved source branch")
    rows = value["requests"]["requests"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4096:
        raise ValueError("nonempty bounded inline request roster")
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"request"} or not isinstance(row["request"], dict):
            raise ValueError("inline row wrapper")
        request = row["request"]
        if not {"content"} <= set(request) <= {"content", "taskType", "title", "outputDimensionality"}:
            raise ValueError("unsupported approved request fields")
        content = request["content"]
        if (not isinstance(content, dict) or set(content) != {"role", "parts"}
                or content["role"] != "user" or not isinstance(content["parts"], list)
                or not 1 <= len(content["parts"]) <= 128):
            raise ValueError("ordinary user text content required")
        for part in content["parts"]:
            if (not isinstance(part, dict) or set(part) != {"text"} or
                    not isinstance(part["text"], str) or not part["text"]):
                raise ValueError("explicit nonempty text part required")
        for field in ("taskType", "title"):
            if field in request and not isinstance(request[field], str):
                raise ValueError("approved text setting")
        if "outputDimensionality" in request and (type(request["outputDimensionality"]) is not int
                or not 1 <= request["outputDimensionality"] <= 100_000):
            raise ValueError("approved dimensionality must be a positive integer")
    return "inline", len(rows)


def review(approved, capture):
    if (not isinstance(approved, dict) or set(approved) != {"schema", "method", "path", "input_config"}
            or approved["schema"] != SCHEMA or approved["method"] != "POST"
            or not isinstance(approved["path"], str)
            or not re.fullmatch(r"/v1(?:alpha|beta)?/models/[A-Za-z0-9_.-]+:asyncBatchEmbedContent", approved["path"])):
        raise ValueError("unsupported approved embedding-batch route")
    expected = approved["input_config"]
    kind, n = source(expected)
    if (not isinstance(capture, dict) or set(capture) != {"method", "path", "body"}
            or not isinstance(capture["method"], str) or not isinstance(capture["path"], str)
            or not isinstance(capture["body"], dict)):
        raise ValueError("captured request envelope required")
    batch = capture["body"].get("batch")
    if not isinstance(batch, dict) or not isinstance(batch.get("inputConfig"), dict):
        raise ValueError("missing captured selected source")
    actual = batch["inputConfig"]
    route_matches = capture["method"] == approved["method"] and capture["path"] == approved["path"]
    selected_matches, approved_digest, observed_digest = _compare_selected(expected, actual)
    try:
        actual_kind, actual_rows = source(actual)
        supported = True
    except ValueError:
        actual_kind, actual_rows, supported = "unsupported", None, False
    return {"matches": route_matches and supported and selected_matches,
            "route_matches": route_matches, "selected_source_matches": selected_matches,
            "observed_source_supported": supported, "approved_source_kind": kind,
            "observed_source_kind": actual_kind, "approved_inline_rows": n,
            "observed_inline_rows": actual_rows,
            "approved_selected_sha256": approved_digest,
            "observed_selected_sha256": observed_digest}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved")
    p.add_argument("captured")
    p.add_argument("--require-approved-sha256", required=True)
    a = p.parse_args()
    try:
        approved, _ = read(a.approved, a.require_approved_sha256)
        capture, _ = read(a.captured)
        result = review(approved, capture)
    except (ValueError, TypeError, OSError, OverflowError, RecursionError):
        print("unavailable: invalid or unapproved request evidence", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["matches"] else 1


if __name__ == "__main__":
    sys.exit(main())
