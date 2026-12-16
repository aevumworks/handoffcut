"""Validate observation bytes against independently declared certified digests."""
from hashlib import sha256
import re


def export_requirements(certifications):
    """Validate extended certification rows and return the required digests."""

    if not isinstance(certifications, list):
        raise ValueError("certifications must be a list")
    expected = {}
    seen = set()
    for r in certifications:
        if (not isinstance(r, dict) or type(r.get("certified")) is not bool
                or any(not isinstance(r.get(k), str) or not r[k].strip()
                       for k in ("receiver", "id"))):
            raise ValueError("invalid certification record")
        key = r["receiver"], r["id"]
        if key in seen:
            raise ValueError("repeated certification key")
        seen.add(key)
        fields = {"receiver", "id", "certified"}
        if r["certified"]:
            fields.add("export_sha256")
            h = r.get("export_sha256")
            if not isinstance(h, str) or re.fullmatch(r"[0-9a-f]{64}", h) is None:
                raise ValueError("expected a lowercase SHA-256 digest")
            expected[key] = h
        if set(r) != fields:
            raise ValueError("unexpected certification fields")
    return expected


def verify_certified_exports(certifications, supplied):
    """Check (receiver, id, raw bytes) against independently committed digests."""
    expected = export_requirements(certifications)
    actual = {}
    for receiver, ident, raw in supplied:
        if any(not isinstance(k, str) or not k.strip() for k in (receiver, ident)):
            raise ValueError("export keys must be nonblank strings")
        key = receiver, ident
        if key in actual or key not in expected or type(raw) is not bytes:
            raise ValueError("unexpected, repeated, or non-byte export")
        actual[key] = sha256(raw).hexdigest()
    if actual != expected:
        raise ValueError("certified export is missing or does not match")
    return {"matched_certified_exports": len(actual)}
