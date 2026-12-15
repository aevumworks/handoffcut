"""Use one read snapshot and never treat an invalid export as a decision."""
from contextlib import closing
from pathlib import Path
import sqlite3

from qualify_export import AUTHORITIES, qualify_snapshot
from sqlite_receiver import CUT, classify, observe


def assess(path, *, scope=AUTHORITIES, latest=False, replayed=()):
    # One pre-bound development operation; the raw observe() boolean is not
    # a coverage claim. Caller must supply scope and replay independently.
    if type(latest) is not bool:
        raise ValueError("latest must be boolean")
    scope = tuple(scope)
    mode = "latest-only" if latest else "full"
    try:
        with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            rows = tuple(observe(db, latest=latest, scopes=scope)[0])
            view = dict(through=CUT, scope=sorted(scope), history=mode, rows=list(rows))
            coverage = qualify_snapshot(db, view, cutoff=CUT, scope=scope, mode=mode, replayed=replayed)
            exact, at_least = classify((rows, coverage["covers_full_history"]))
    except ValueError:
        return {"status": "invalid_evidence"}
    except (sqlite3.Error, OSError):
        return {"status": "error"}
    return {
        "status": "ok",
        "exactly_once": exact,
        "at_least_once": at_least,
        "covers_full_history": coverage["covers_full_history"],
    }
