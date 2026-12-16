"""Canonical, observation-only H1 projection for paired development controls."""
from dataclasses import dataclass
import json

ROLES = {"target", "other"}
VERSIONS = {"wanted", "different", "unknown"}


@dataclass(frozen=True)
class Receipt:
    # Qualified physical identity; names never reach the scorer.
    authority: str
    id: str
    role: str
    version: str


def project(receipts, *, retain_identity):
    """Preserve observable row multiplicity in either arm.

    Caller provides qualified physical rows. Order, identifiers, clocks, retry
    flags and export digests are neither emitted nor used as tie breakers.
    """
    if type(retain_identity) is not bool:
        raise ValueError("identity arm must be boolean")
    groups = {}
    visible = []
    for entry in receipts:
        if (type(entry) is not Receipt or not isinstance(entry.authority,str) or not entry.authority
                or not isinstance(entry.id,str) or not entry.id or not isinstance(entry.role,str)
                or not isinstance(entry.version,str) or entry.role not in ROLES or entry.version not in VERSIONS):
            raise ValueError("invalid projected receipt")
        effect = (entry.authority,entry.id)
        fields = (entry.role,entry.version)
        if effect not in groups:
            groups[effect] = (fields,0)
        if groups[effect][0] != fields:
            raise ValueError("conflicting evidence for one qualified ID")
        groups[effect] = (fields,groups[effect][1]+1)
        visible.append(fields)
    if not retain_identity:
        result = [list(row) for row in sorted(visible)]
    else:
        # For tied field/count groups any order yields exactly the same rows.
        result = [[*fields, alias] for alias,(fields,count) in enumerate(sorted(groups.values()))
                  for _ in range(count)]
    return json.dumps(result,separators=(",",":"),ensure_ascii=True).encode("ascii")


def score_full_history(payload):
    """Exactly once, for qualified full-history development projections ONLY.

    The data cannot certify completeness. The caller must check it upstream.
    Re-project to reject alternate spellings, row order and arbitrary aliases.
    """
    rows = json.loads(payload.decode("ascii"))
    if type(rows) is not list:
        raise ValueError("expected projected rows")
    retained = bool(rows and type(rows[0]) is list and len(rows[0]) == 3)
    receipts = []
    for i, row in enumerate(rows):
        if type(row) is not list or len(row) != (3 if retained else 2):
            raise ValueError("unexpected row shape")
        alias = row[2] if retained else i
        if type(alias) is not int or alias < 0:
            raise ValueError("expected an anonymous index")
        receipts.append(Receipt("local", str(alias), row[0], row[1]))
    if project(receipts, retain_identity=retained) != payload:
        raise ValueError("noncanonical projection")

    if not rows or any(r.role != "target" or r.version == "different" for r in receipts):
        return "no"
    if retained:
        if len({r.id for r in receipts}) > 1:
            return "no"
    # A single qualified ID must expose one consistent (role, version) pair,
    # even when the exposed version is unknown. Distinct fields therefore
    # imply distinct effects without exposing identity.
    elif len({(r.role, r.version) for r in receipts}) > 1:
        return "no"
    if any(r.version == "unknown" for r in receipts) or (not retained and len(rows) > 1):
        return "unknown"
    return "yes"


if __name__ == "__main__":
    import hashlib
    import sys

    if len(sys.argv) != 1:
        sys.exit(2)
    data = sys.stdin.buffer.read()
    try:
        decision = score_full_history(data)
    except (ValueError, RecursionError):
        sys.exit(2)  # Invalid ingress is not a scored abstention.
    print(hashlib.sha256(data).hexdigest(), decision)
