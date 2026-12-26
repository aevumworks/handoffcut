"""SQLite idempotency-key collision: zero inserted rows need payload identity evidence."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

CASES=("same_request","different_payload","different_version","different_target")
OP="release-17"
TARGET="archive-inbox"


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def example(mode):
    if mode not in CASES:raise ValueError("unknown fictional mode")
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"receiver.sqlite"
        with closing(sqlite3.connect(path,isolation_level=None)) as writer, \
             closing(sqlite3.connect(path,isolation_level=None)) as reader:
            writer.executescript("CREATE TABLE effects(id INTEGER PRIMARY KEY,op TEXT NOT NULL,"
                                 "target TEXT NOT NULL,version TEXT NOT NULL,payload BLOB NOT NULL,"
                                 "UNIQUE(op,target));")
            insert=("INSERT INTO effects(op,target,version,payload) VALUES(?,?,?,?) "
                    "ON CONFLICT(op,target) DO NOTHING RETURNING id")
            query="SELECT id,version,payload FROM effects WHERE op=? AND target=?"
            writer.execute("BEGIN IMMEDIATE")
            first=writer.execute(insert,(OP,TARGET,"v2",b"original fictional bytes")).fetchall()
            before=reader.execute(query,(OP,TARGET)).fetchall()
            writer.commit()
            version="v3" if mode=="different_version" else "v2"
            payload=b"different fictional bytes" if mode=="different_payload" else b"original fictional bytes"
            target="other-inbox" if mode=="different_target" else TARGET
            writer.execute("BEGIN IMMEDIATE")
            returned=writer.execute(insert,(OP,target,version,payload)).fetchall()
            stored=writer.execute(query,(OP,target)).fetchall()
            assert len(stored)==1
            ident,stored_version,stored_payload=stored[0]
            # An empty RETURNING result is ambiguous by itself.
            same=stored_version==version and stored_payload==payload
            outcome="applied" if returned else "replayed" if same else "key_conflict"
            if same:writer.commit()
            else:writer.rollback()
            settled=reader.execute(query,(OP,target)).fetchall()
            def export(payload_bound):
                return {"complete":True,"effects":[{"authority":"fixture-receiver","effectId":str(i),
                    "matches":v==version and (data==payload if payload_bound else True)}
                    for i,v,data in settled]}
            return {"mode":mode,"sqlite":sqlite3.sqlite_version,"first_returned":first,
                    "reader_before_first_commit_count":len(before),
                    "second_returned":returned,"naive_successful_statement":True,
                    "bound_outcome":outcome,"request_payload_sha256":digest(payload),
                    "stored_payload_sha256":digest(stored_payload),"effect_id":str(ident),
                    "version_only_export":export(False),"bound_export":export(True),
                    "settled_effect_count":len(reader.execute("SELECT id FROM effects").fetchall())}


if __name__=="__main__":print(json.dumps([example(mode) for mode in CASES],indent=2))
