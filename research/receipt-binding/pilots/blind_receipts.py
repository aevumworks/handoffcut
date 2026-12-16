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

