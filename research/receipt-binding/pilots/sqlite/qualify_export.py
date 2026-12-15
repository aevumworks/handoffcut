"""Qualify one SQLite development export against a separate physical reader."""
from collections import Counter
from contextlib import closing
import sqlite3
from pathlib import Path

AUTHORITIES = ("thread", "room")


def canonical(row):
    if not isinstance(row, (tuple, list)) or len(row) != 4:
        raise ValueError("malformed effect row")
    authority, eid, version, tick = row
    if (authority not in AUTHORITIES or not isinstance(eid, str) or not eid
            or not isinstance(version, str) or not version or type(tick) is not int or tick < 0):
        raise ValueError("invalid authority, identity, version or logical tick")
    return tuple(row)


def qualify(physical_db, view, **contract):
    """Open the closed development fixture for standalone qualification."""
    with closing(sqlite3.connect(Path(physical_db).resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        return qualify_snapshot(conn, view, **contract)


def qualify_snapshot(conn, view, *, cutoff, scope=AUTHORITIES, mode="full", replayed=()):
    """Compare exact row multisets under externally declared fixture parameters.

    All writes are frozen before this query. tick is logical, not wall clock.
    Replay contract is a list of qualified IDs, one entry per extra row.
    No agreement here certifies a live or untrusted SQLite database.
    """
    if (type(cutoff) is not int or cutoff < 0 or
            not isinstance(scope, (tuple, list)) or not scope or
            any(s not in AUTHORITIES for s in scope) or len(set(scope)) != len(scope) or
            mode not in ("full", "latest-only")):
        raise ValueError("invalid independently declared envelope")
    if (not isinstance(view, dict) or set(view) != {"through", "scope", "history", "rows"}
            or type(view["through"]) is not int or view["through"] != cutoff
            or view["scope"] != sorted(scope) or view["history"] != mode
            or not isinstance(view["rows"], list)):
        raise ValueError("export envelope does not match its contract")

    # Read only the physical sink, never the observer receipt table or its helper.
    rows = [canonical(r) for r in conn.execute("""
        SELECT authority,effect_id,version,tick FROM inbox
        WHERE tick<=? ORDER BY tick,rowid
    """, (cutoff,)).fetchall()]
    if len({r[:2] for r in rows}) != len(rows):
        raise ValueError("physical identity is not immutable and unique")
    originals = [r for r in rows if r[0] in scope]
    if mode == "latest-only":
        originals = list({r[0]:r for r in originals}.values())
    identities = {r[:2]:r for r in originals}
    if len(identities) != len(originals):
        raise ValueError("physical identity is not immutable and unique")
    expected = Counter(originals)
    for pair in replayed:
        if (not isinstance(pair, (tuple, list)) or len(pair) != 2
                or any(not isinstance(v, str) for v in pair) or tuple(pair) not in identities):
            raise ValueError("declared replay not present in projected history")
        expected[identities[tuple(pair)]] += 1
    received = Counter(canonical(r) for r in view["rows"])
    if received != expected:
        raise ValueError("export rows do not match independently reconstructed history")
    return {
        "covers_full_history": mode == "full" and set(scope) == set(AUTHORITIES),
        "checked_rows": sum(received.values()),
        "checked_distinct": len(received),
    }

