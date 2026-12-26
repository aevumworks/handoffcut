"""Native SQLite RETURNING is not necessarily the final triggered receiver state."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

MODES=("no_trigger","same_version_trigger","different_version_trigger")


def example(mode):
    if mode not in MODES:
        raise ValueError("unsupported fixture")
    with TemporaryDirectory(prefix="handoff-returning-") as tmp:
        path=Path(tmp)/"store.sqlite"
        with closing(sqlite3.connect(path)) as writer,closing(sqlite3.connect(path)) as receiver:
            writer.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY, op TEXT UNIQUE NOT NULL, version TEXT NOT NULL)")
            writer.commit()
            if mode!="no_trigger":
                # Literal controlled statements, no caller-supplied SQL.
                version="'v2'" if mode=="same_version_trigger" else "'v1'"
                writer.executescript("CREATE TRIGGER rewrite_version AFTER INSERT ON effects BEGIN "
                                     "UPDATE effects SET version="+version+" WHERE id=NEW.id; END;")
            query="SELECT id,op,version FROM effects ORDER BY id"
            writer.execute("BEGIN")
            rows=writer.execute("INSERT INTO effects(op,version) VALUES('wanted','v2') RETURNING id,version").fetchall()
            changes=writer.execute("SELECT changes()").fetchone()[0]
            writer_view=writer.execute(query).fetchall()
            pending_view=receiver.execute(query).fetchall()
            writer.commit()
            settled=receiver.execute(query).fetchall()
            # This complete assertion is valid only for this closed synthetic
            # store/operation/cut and independent settled read.
            export={"complete":True,"effects":[{"authority":"fixture-receiver","effectId":str(id_),
                     "matches":version=="v2"} for id_,op,version in settled if op=="wanted"]}
            return {"mode":mode,"sqlite":sqlite3.sqlite_version,"returning":rows,"changes":changes,
                    "writer_after_statement":writer_view,"reader_before_commit":pending_view,
                    "reader_after_commit":settled,"export":export}


if __name__=="__main__":
    print(json.dumps([example(mode) for mode in MODES],indent=2))
