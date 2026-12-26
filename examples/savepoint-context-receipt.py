"""Observe outer vs inner SQLite savepoints inside Python connection contexts."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

MODES = ("legacy-empty", "legacy-dml", "explicit-begin", "pep249")


class ExpectedRollback(Exception):
    pass


def replay(mode, outcome):
    if mode not in MODES or outcome not in ("commit", "rollback"):
        raise ValueError("invalid synthetic case")
    with tempfile.TemporaryDirectory() as td:
        path = Path(td)/"receipt.sqlite"
        with closing(sqlite3.connect(path, isolation_level=None)) as setup:
            setup.execute("CREATE TABLE effects (id INTEGER PRIMARY KEY, op TEXT UNIQUE, version TEXT)")
        if mode == "pep249":
            if sys.version_info < (3, 12):
                raise ValueError("PEP 249 autocommit=False requires Python 3.12+")
            opts = {"autocommit": False}
        else:
            opts = {"isolation_level": "DEFERRED"}
            if hasattr(sqlite3, "LEGACY_TRANSACTION_CONTROL"):
                opts["autocommit"] = sqlite3.LEGACY_TRANSACTION_CONTROL
        sql = "SELECT id, version FROM effects WHERE op = ?"
        with closing(sqlite3.connect(path, **opts)) as writer, closing(
                sqlite3.connect(path, isolation_level=None)) as reader:
            def seen():
                return reader.execute(sql, ("wanted",)).fetchall()
            evidence = {}
            try:
                with writer:
                    evidence["transaction_on_enter"] = writer.in_transaction
                    if mode == "explicit-begin":
                        writer.execute("BEGIN")
                    elif mode == "legacy-dml":
                        writer.execute("INSERT INTO effects(op,version) VALUES (?,?)", ("other", "v2"))
                    evidence["outer_transaction_before_savepoint"] = writer.in_transaction
                    writer.execute("SAVEPOINT inner")
                    writer.execute("INSERT INTO effects(op,version) VALUES (?,?)", ("wanted", "v2"))
                    evidence["insert_id"] = writer.execute("SELECT last_insert_rowid()").fetchone()[0]
                    evidence["visible_before_release"] = seen()
                    writer.execute("RELEASE inner")
                    evidence["release_succeeded"] = True
                    evidence["transaction_after_release"] = writer.in_transaction
                    evidence["visible_after_release"] = seen()
                    if outcome == "rollback":
                        raise ExpectedRollback("synthetic exception after successful release")
            except ExpectedRollback:
                evidence["exception_observed"] = True
            else:
                evidence["exception_observed"] = False
            evidence["visible_after_context"] = seen()
        # No further writer in this closed fixture; fresh receiver connection.
        with closing(sqlite3.connect(path, isolation_level=None)) as receiver:
            rows = receiver.execute(sql, ("wanted",)).fetchall()
        return {"python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
                "mode": mode, "outcome": outcome, **evidence, "visible_after_close": rows,
                "receiver_export": {"complete": True, "effects": [
                    {"authority": "synthetic-sqlite", "effectId": str(ident), "matches": version == "v2"}
                    for ident, version in rows]}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("outcome", choices=("commit", "rollback"))
    parser.add_argument("--export-only", action="store_true")
    args = parser.parse_args()
    try:
        result = replay(args.mode, args.outcome)
    except ValueError as e:
        parser.error(str(e))
    print(json.dumps(result["receiver_export"] if args.export_only else result))
