"""Compare an approved ordered image-reference plan with a captured JSON edit request."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 4 * 1024 * 1024


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate key")
        result[k] = v
    return result


def load(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("input budget")
    return raw, json.loads(raw, object_pairs_hook=unique,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def reference(value):
    if type(value) is not dict or len(value) != 1:
        raise ValueError("one literal reference required")
    kind, ref = next(iter(value.items()))
    if type(ref) is not str or not 1 <= len(ref) <= 8192 or not ref.isprintable():
        raise ValueError("invalid literal reference")
    if kind == "file_id" and ref.startswith("file-") and len(ref) > 5:
        return kind, ref
    if kind == "image_url":
        u = urlsplit(ref)
        if u.scheme == "https" and u.hostname and not u.username and not u.password:
            return kind, ref
    raise ValueError("unsupported reference: use file id or literal HTTPS URL")


def project(body, *, approved=False):
    if type(body) is not dict:
        raise ValueError("body must be an object")
    allowed = {"images", "mask", "markup"}
    if approved and set(body) - allowed:
        raise ValueError("unexpected contract field")
    if "image" in body:
        raise ValueError("legacy upload out of scope")
    images = body.get("images")
    if type(images) is not list or not 1 <= len(images) <= 64:
        raise ValueError("ordered image reference roster required")
    selected = [name for name in ("mask", "markup") if name in body]
    if len(selected) > 1:
        raise ValueError("select at most one approved overlay")
    overlay = (selected[0], reference(body[selected[0]])) if selected else None
    return tuple(reference(x) for x in images), overlay


def review(contract, observations):
    if type(contract) is not dict or set(contract) != {"schema", "references"} or contract["schema"] != "handoffcut.image-edit-references.v1":
        raise ValueError("contract")
    expected = project(contract["references"], approved=True)
    if type(observations) is not list or len(observations) > 64:
        raise ValueError("bounded observed request list required")
    if len(observations) != 1:
        return {"matched": False, "request_count": len(observations), "differences": ["request_count"]}
    row = observations[0]
    if type(row) is not dict or set(row) != {"content_type", "body"}:
        raise ValueError("observed request layout")
    kind = row["content_type"]
    if type(kind) is not str or kind.split(";", 1)[0].strip().lower() != "application/json":
        return {"matched": False, "request_count": 1, "differences": ["not_json"]}
    try:
        actual = project(row["body"])
    except ValueError:
        return {"matched": False, "request_count": 1, "differences": ["unsupported_reference_declaration"]}
    changes = [k for k, a, b in zip(("ordered_images", "overlay"), expected, actual) if a != b]
    return {"matched": not changes, "request_count": 1, "differences": changes}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract")
    p.add_argument("observations")
    p.add_argument("--require-contract-sha256", required=True)
    a = p.parse_args()
    try:
        raw, c = load(a.contract)
        if hashlib.sha256(raw).hexdigest() != a.require_contract_sha256:
            raise ValueError("pin mismatch")
        _, o = load(a.observations)
        result = review(c, o)
    except (ValueError, OSError, UnicodeError, RecursionError):
        p.exit(2, "image edit reference evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
