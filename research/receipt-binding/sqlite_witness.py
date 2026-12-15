"""Three committed SQLite histories, one producer transcript. Python 3.10+.

Run: python3 -B sqlite_witness.py
Uses only a temporary database on this machine. Faults are deterministic:
rollback before commit vs discarded response after commit. The receiver is a
toy inbox, not a test of a real service. No packets or messages are sent.
"""

import json
import sqlite3
import tempfile
from pathlib import Path

# One obligation, one receiver. A request key is NOT a receiver effect ID.
REQUEST = ("op-1", "run-7", "thread-8", "v2")


def run(folder, scenario, drop_before_commit, idempotent):
    db = Path(folder) / (scenario + ".sqlite")
    sink = sqlite3.connect(db, isolation_level=None)
    try:
        sink.execute("CREATE TABLE inbox (id INTEGER PRIMARY KEY, op, run, dest, rev)")
        sink.execute("CREATE TABLE audit (attempt INTEGER PRIMARY KEY, effect INTEGER)")
        if idempotent:
            sink.execute("CREATE UNIQUE INDEX once_per_op ON inbox(op)")
        trace = []
        for attempt in (1, 2):
            sink.execute("BEGIN")
            if idempotent:
                sink.execute("INSERT INTO inbox(op, run, dest, rev) VALUES(?,?,?,?) "
                             "ON CONFLICT(op) DO NOTHING", REQUEST)
                effect, = sink.execute("SELECT id FROM inbox WHERE op=?", (REQUEST[0],)).fetchone()
            else:
                effect = sink.execute("INSERT INTO inbox(op, run, dest, rev) "
                                      "VALUES(?,?,?,?)", REQUEST).lastrowid
            sink.execute("INSERT INTO audit VALUES(?,?)", (attempt, effect))
            if attempt == 1 and drop_before_commit:
                sink.execute("ROLLBACK")
            else:
                sink.execute("COMMIT")
            # Sender sees no acknowledgement of attempt 1 in either fault.
            # The producer API exposes success/failure, not receiver row IDs.
            trace.append({"attempt": attempt, "request": REQUEST,
                          "reply": "timeout" if attempt == 1 else "ok"})
    finally:
        sink.close()

    # Reopen read-only. The oracle reads physical inbox rows, independently of
    # the per-attempt reconciliation records against which the rules are tested.
    check = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        count, = check.execute("SELECT COUNT(*) FROM inbox").fetchone()
        audit = check.execute(
            "SELECT a.attempt, i.op, i.run, i.dest, i.rev, i.id "
            "FROM audit a JOIN inbox i ON i.id=a.effect ORDER BY a.attempt"
        ).fetchall()
    finally:
        check.close()
    return {
        "producer": {"attempts": trace, "status": "done"},
        "receiver_audit": audit,
        "actual_inbox_rows": count,
        "one_effect_by_reconciled_id": len({r[-1] for r in audit}) == 1,
        "one_effect_by_request_key": len({r[1] for r in audit}) == 1,
    }


def experiment():
    with tempfile.TemporaryDirectory(prefix="receipt-experiment-") as folder:
        a = run(folder, "rollback", True, False)
        b = run(folder, "lost_reply", False, False)
        c = run(folder, "deduplicated", False, True)
    checks = {
        "identical_producer_views": a["producer"] == b["producer"] == c["producer"],
        "physical_effects_1_2_1": [x["actual_inbox_rows"] for x in (a, b, c)] == [1, 2, 1],
        "equal_after_erasing_receiver_id": (
            [r[:-1] for r in b["receiver_audit"]] == [r[:-1] for r in c["receiver_audit"]]),
        "request_key_false_close": b["one_effect_by_request_key"] and b["actual_inbox_rows"] > 1,
        "receiver_id_distinguishes": (
            [x["one_effect_by_reconciled_id"] for x in (a, b, c)] == [True, False, True]),
    }
    if not all(checks.values()):
        raise AssertionError(checks)
    return {"checks": checks, "rollback_before_commit": a, "lost_reply_after_commit": b,
            "lost_reply_with_unique_operation_key": c}


if __name__ == "__main__":
    print(json.dumps(experiment(), sort_keys=True, indent=2))
