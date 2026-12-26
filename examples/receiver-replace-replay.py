"""Native SQLite replay: a matching logical row can lose receiver identity and dependents."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

CASES = {
    "ignore":"INSERT INTO receiver(op,version) VALUES(?,?) ON CONFLICT(op) DO NOTHING",
    "update":"INSERT INTO receiver(op,version) VALUES(?,?) ON CONFLICT(op) DO UPDATE SET version=excluded.version",
    "replace":"INSERT OR REPLACE INTO receiver(op,version) VALUES(?,?)",
}


def example(name):
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"receiver.sqlite"
        with closing(sqlite3.connect(path)) as writer, closing(sqlite3.connect(path)) as reader:
            writer.execute("PRAGMA foreign_keys=ON")
            reader.execute("PRAGMA foreign_keys=ON")
            if writer.execute("PRAGMA foreign_keys").fetchone()[0]!=1:
                raise RuntimeError("foreign key enforcement unavailable")
            writer.executescript("""
                CREATE TABLE receiver(id INTEGER PRIMARY KEY AUTOINCREMENT,
                    op TEXT UNIQUE NOT NULL, version TEXT NOT NULL);
                CREATE TABLE attachment(id INTEGER PRIMARY KEY,
                    parent INTEGER NOT NULL REFERENCES receiver(id) ON DELETE CASCADE);
                INSERT INTO receiver(op,version) VALUES('wanted','v2');
                INSERT INTO attachment VALUES(1,1);
            """)
            def observed():
                return {"receiver":reader.execute(
                          "SELECT id,op,version FROM receiver ORDER BY id").fetchall(),
                        "attachments":reader.execute(
                          "SELECT id,parent FROM attachment ORDER BY id").fetchall()}
            before=observed()
            writer.execute("BEGIN")
            cur=writer.execute(CASES[name]+" RETURNING id,version",("wanted","v2"))
            returned=cur.fetchall()
            changes=writer.execute("SELECT changes()").fetchone()[0]
            during=observed()
            writer.commit()
            after=observed()
            return {"case":name,"sqlite":sqlite3.sqlite_version,"changes":changes,
                    "returning":returned,"before":before,"reader_while_open":during,
                    "after":after,"same_logical_row":len(after["receiver"])==1 and
                        after["receiver"][0][1:]==before["receiver"][0][1:],
                    "same_row_identity":after["receiver"]==before["receiver"],
                    "attachments_preserved":after["attachments"]==before["attachments"]}


if __name__=="__main__":
    print(json.dumps([example(name) for name in CASES],indent=2))
