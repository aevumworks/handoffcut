"""Closed WAL replay: reader connection independence does not guarantee freshness."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


def rows(con):
    return con.execute("SELECT op,version FROM effects ORDER BY op").fetchall()


def exported(data):
    # Deliberately only used for the independently settled fresh observation
    # or a labeled counterfactual that promotes old rows as current.
    return {"complete": True, "effects": [
        {"authority": "synthetic-receiver", "effectId": op, "matches": v == "v2"}
        for op, v in data
    ]}


def case(path, mode, commit, pin):
    with closing(sqlite3.connect(path, isolation_level=None)) as writer, \
            closing(sqlite3.connect(path, isolation_level=None)) as reader:
        if writer.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
            raise RuntimeError("WAL fixture unavailable")
        writer.execute("CREATE TABLE effects(op TEXT PRIMARY KEY, version TEXT)")
        if mode != "insert":
            writer.execute("INSERT INTO effects VALUES ('wanted',?)",
                           ("v1" if mode == "update" else "v2",))
        reader.execute("BEGIN")
        before = rows(reader) if pin else None
        writer.execute("BEGIN")
        if mode == "insert":
            writer.execute("INSERT INTO effects VALUES ('wanted','v2')")
        elif mode == "update":
            writer.execute("UPDATE effects SET version='v2' WHERE op='wanted'")
        elif mode == "delete":
            writer.execute("DELETE FROM effects WHERE op='wanted'")
        else:
            raise ValueError("unknown fixture")
        writer.commit() if commit else writer.rollback()
        # No writer runs after this point. The old reader may still be
        # inside a snapshot whose first read predated settlement.
        old = rows(reader)
        with closing(sqlite3.connect(path, isolation_level=None)) as fresh:
            current = rows(fresh)
        reader.rollback()
        reopened = rows(reader)
        if reopened != current:
            raise AssertionError("fresh reads disagree in a closed fixture")
        return {
            "mode": mode, "writer_committed": commit, "writer_settled": True,
            "first_read_before_settlement": pin, "before": before,
            "old_reader_after_settlement": old, "fresh_reader_after_settlement": current,
            "same_connection_after_ending_snapshot": reopened,
            "counterfactual_old_rows_as_current_export": exported(old),
            "fresh_current_export": exported(current)
        }


def replay():
    with TemporaryDirectory(prefix="receiver-snapshot-") as td:
        root = Path(td)
        cases = {f"{mode}_{'commit' if commit else 'rollback'}":
                 case(root/f"{mode}-{commit}.db", mode, commit, True)
                 for mode in ("insert", "update", "delete") for commit in (True, False)}
        cases["begin_without_first_read"] = case(root/"deferred.db", "insert", True, False)
        return cases


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
