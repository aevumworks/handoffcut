"""SQLite development witness: read independent decision and effect evidence."""
from contextlib import closing
from pathlib import Path
import sqlite3

from qualify_export import AUTHORITIES, qualify_snapshot
from silence import Decision, classify_silence
from sqlite_receiver import CUT, observe

DECISION_LEDGER = """
CREATE TABLE decision_log (
  obligation TEXT NOT NULL, source TEXT NOT NULL, state TEXT NOT NULL,
  reason TEXT NOT NULL, tick INTEGER NOT NULL, receipt_id TEXT NOT NULL
)
"""


def assess(path, contract, *, trusted_source, complete_decisions, scope=AUTHORITIES):
    """Controlled single-operation database; complete_decisions is a caller premise."""
    if contract.cutoff != CUT:
        raise ValueError("the SQLite development observer uses a fixed logical cutoff")
    try:
        with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            rows = list(observe(db, scopes=scope)[0])
            view = dict(through=CUT, scope=sorted(scope), history="full", rows=rows)
            coverage = qualify_snapshot(db, view, cutoff=CUT, scope=scope)
            decisions = [Decision(*r) for r in db.execute(
                """SELECT obligation,source,state,reason,tick,receipt_id
                   FROM decision_log WHERE obligation=? AND source=?""",
                (contract.obligation,trusted_source))]
            result = classify_silence(contract,
                physical_effects_lower_bound=coverage["checked_distinct"],
                full_effect_coverage=coverage["covers_full_history"],
                authoritative_decisions=decisions, full_decision_coverage=complete_decisions,
                trusted_source=trusted_source)
    except ValueError:
        return {"status":"invalid_evidence"}
    except (sqlite3.Error,OSError):
        return {"status":"error"}
    return {"status":"invalid_evidence"} if result == "invalid_evidence" else {"status":"ok","silence":result}
