"""Development-only receiver adapter, not a held-out transport. Python 3.10+.

Run: python sqlite_receiver.py
Scope: one synthetic operation in a fresh database. Rows commit together in
one fixture transaction; ticks are event labels, not measured commit times.
The inclusive logical cutoff is tick 30. At equal ticks, the original inbox
row order wins, not the order in which an export repeats a receipt.
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

CUT = 30
SINKS = ("thread", "room")
DDL = """
CREATE TABLE inbox (
  authority TEXT NOT NULL CHECK(authority IN ('thread', 'room')),
  effect_id TEXT NOT NULL CHECK(length(effect_id)>0),
  version TEXT NOT NULL CHECK(length(version)>0),
  tick INTEGER NOT NULL CHECK(tick>=0),
  PRIMARY KEY(authority,effect_id)
);
CREATE TRIGGER immutable_update BEFORE UPDATE ON inbox
BEGIN SELECT RAISE(ABORT,'immutable effect'); END;
CREATE TRIGGER immutable_delete BEFORE DELETE ON inbox
BEGIN SELECT RAISE(ABORT,'immutable effect'); END;
CREATE TABLE receipts (
  seq INTEGER PRIMARY KEY, origin INTEGER NOT NULL,
  authority TEXT, effect_id TEXT, version TEXT, tick INTEGER
);
CREATE TRIGGER record AFTER INSERT ON inbox
BEGIN
  INSERT INTO receipts(origin,authority,effect_id,version,tick)
  VALUES(NEW.rowid,NEW.authority,NEW.effect_id,NEW.version,NEW.tick);
END;
"""


def truth(db):
    """Inspect actual persisted effects, not log entries or status reports."""
    n, good = db.execute("""
        SELECT COUNT(*), COUNT(CASE WHEN authority='thread' AND version='v2'
                                     THEN 1 END) FROM inbox WHERE tick<=?
    """, (CUT,)).fetchone()
    return n, ("yes" if n == good == 1 else "no", "yes" if good else "no")


def observe(db, latest=False, scopes=SINKS):
    """Read a closed fixture after all writes; project only eligible receipts."""
    rows = [tuple(row) for row in db.execute("""
        SELECT authority,effect_id,version,tick FROM receipts
        WHERE tick<=? ORDER BY tick,origin,seq
    """, (CUT,)) if row[0] in scopes]
    if latest:
        rows = list({row[0]: row for row in rows}.values())
    # Coverage is guaranteed only by this controlled fixture's atomic trigger,
    # append-only history and closed run. Not a certificate for arbitrary input.
    return rows, not latest and set(scopes) == set(SINKS)


def classify(observation):
    """One already-scoped operation; cannot infer absence from partial views."""
    rows, complete = observation
    effects = {}
    for authority, eid, version, tick in rows:
        if (authority not in SINKS or not isinstance(eid, str) or not eid
                or not isinstance(version, str) or not version
                or type(tick) is not int or not 0 <= tick <= CUT):
            return "unknown", "unknown"
        key = authority, eid
        if effects.setdefault(key, (version, tick)) != (version, tick):
            return "unknown", "unknown"
    matched = [a == "thread" and v == "v2" for (a, _), (v, _) in effects.items()]
    exact = "unknown"
    if len(matched) > 1 or False in matched:
        exact = "no"
    elif complete is True:
        exact = "yes" if matched else "no"
    return exact, "yes" if any(matched) else ("no" if complete is True else "unknown")


def fixture(events, replay=False):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "receiver.db"
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("PRAGMA recursive_triggers=ON")
            writer.executescript(DDL)
            with writer:
                writer.executemany("INSERT INTO inbox VALUES(?,?,?,?)", events)
                if replay:
                    writer.execute("""
                        INSERT INTO receipts(origin,authority,effect_id,version,tick)
                        SELECT origin,authority,effect_id,version,tick FROM receipts
                        ORDER BY seq DESC LIMIT 1
                    """)
            writer.execute("INSERT INTO inbox VALUES('room','rolled-back','v1',32)")
            writer.rollback()
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            return truth(db), observe(db), observe(db, True), observe(db, scopes=("thread",))


GOOD = ("thread", "42", "v2", 23)
CASES = {
    "single": ([GOOD], False),
    "replayed-log": ([GOOD], True),
    "duplicate-v2": ([("thread", "41", "v2", 11), GOOD], False),
    "superseded-v1": ([("thread", "41", "v1", 11), GOOD], False),
    "wrong-only": ([("thread", "41", "v1", 11)], False),
    "wrong-latest": ([GOOD, ("thread", "43", "v1", 25)], False),
    "empty": ([], False),
    **{f"parent-{t}": ([GOOD, ("room", "42", "v2", t)], False)
       for t in (29, 30, 31)},
}


def run():
    result = {}
    for label, args in CASES.items():
        (count, oracle), history, latest, scoped = fixture(*args)
        if classify(history) != oracle:
            raise AssertionError(label)
        for partial in (latest, scoped):
            if any(x != "unknown" and x != y for x, y in zip(classify(partial), oracle)):
                raise AssertionError((label, partial))
        result[label] = dict(effects=count, history_rows=len(history[0]),
                             oracle=oracle, latest=latest[0],
                             latest_decision=classify(latest), thread_only=classify(scoped))
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))

