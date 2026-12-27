"""An append-only receiver's completeness watermark must accompany its snapshot."""
from contextlib import closing
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory


def case(path, outcome, cutoff):
    with closing(sqlite3.connect(path, isolation_level=None)) as writer, \
            closing(sqlite3.connect(path, isolation_level=None)) as old, \
            closing(sqlite3.connect(path, isolation_level=None)) as fresh:
        if writer.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
            raise RuntimeError("WAL unavailable")
        writer.executescript("""
            CREATE TABLE effects(seq INTEGER PRIMARY KEY, version TEXT);
            CREATE TABLE coverage(settled_through INTEGER NOT NULL);
            BEGIN;
            INSERT INTO effects VALUES(1,'v2');
            INSERT INTO coverage VALUES(1);
            COMMIT;
        """)
        def rows(con):
            return con.execute("SELECT seq,version FROM effects WHERE seq<=? ORDER BY seq",
                               (cutoff,)).fetchall()
        def watermark(con):
            return con.execute("SELECT settled_through FROM coverage").fetchone()[0]
        def export(data, observed):
            return {"complete": observed >= cutoff,
                    "effects": [{"authority": "synthetic-receiver",
                                 "effectId": str(seq), "matches": version == "v2"}
                                for seq, version in data]}
        old.execute("BEGIN")
        old_rows = rows(old)  # Pins the read snapshot.
        writer.execute("BEGIN")
        if outcome != "unchanged":
            writer.execute("INSERT INTO effects VALUES(2,'v2')")
            writer.execute("UPDATE coverage SET settled_through=2")
        if outcome == "rollback":
            writer.rollback()
        else:
            writer.commit()
        fresh.execute("BEGIN")
        fresh_rows, fresh_watermark = rows(fresh), watermark(fresh)
        old_watermark = watermark(old)
        old.rollback()
        fresh.rollback()
        # Only for this counterfactual: rows and coverage came from different
        # transactions. Same-snapshot coverage is the intended policy.
        mixed = export(old_rows, fresh_watermark)
        return {"cutoff": cutoff, "old_watermark": old_watermark,
                "fresh_watermark": fresh_watermark, "old_rows": old_rows,
                "fresh_rows": fresh_rows, "mixed_export": mixed,
                "snapshot_export": export(old_rows, old_watermark),
                "fresh_export": export(fresh_rows, fresh_watermark)}


def replay():
    with TemporaryDirectory(prefix="receiver-watermark-") as tmp:
        root = Path(tmp)
        return {name: case(root / (name + ".db"), mode, cutoff)
                for name, mode, cutoff in (
                    ("commit_new_cutoff", "commit", 2),
                    ("commit_old_cutoff", "commit", 1),
                    ("rollback_future_cutoff", "rollback", 2),
                    ("rollback_old_cutoff", "rollback", 1),
                    ("unchanged_old_cutoff", "unchanged", 1),
                )}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
