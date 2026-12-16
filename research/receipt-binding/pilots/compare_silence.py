"""Cross-check independent controls for intentionally silent delivery."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
JSONL = """
import json, sys
from pathlib import Path
from tempfile import TemporaryDirectory
from receiver import OP, create, commit, seal, export
from decision_audit import write_log
from checked_silence import assess

case=json.load(sys.stdin)
scope_authority={"target":"iris","other":"ochre"}
with TemporaryDirectory() as d:
    d=Path(d); physical=d/"physical"; view=d/"view"; log=d/"decisions"
    create(physical)
    for auth,tick in case["effects"]:
        commit(physical,scope_authority[auth],"p0",tick,"v2")
    seal(physical,31)
    scope=tuple(scope_authority[s] for s in case["scope"])
    export(physical,view,30,scope=scope)
    try:
        write_log(log,case["log"])
    except ValueError:
        print(json.dumps({"status":"invalid_evidence"}))
        sys.exit(0)
    print(json.dumps(assess(physical,view,log,obligation=OP,source="controller",
                            cutoff=30,scope=scope,authorized_reasons=case["policy"],
                            complete_decisions=case["decision_coverage"])))
"""
SQLITE = """
import json,sqlite3,sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from sqlite_receiver import DDL
from checked_silence import DECISION_LEDGER, assess
from silence import Contract

case=json.load(sys.stdin)
scope_authority={"target":"thread","other":"room"}
with TemporaryDirectory() as d:
    path=Path(d)/"sink.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(DDL+DECISION_LEDGER)
        with db:
            for auth,tick in case["effects"]:
                db.execute("INSERT INTO inbox VALUES (?,?,?,?)",(scope_authority[auth],"p0","v2",tick))
            for event in case["log"]:
                db.execute("INSERT INTO decision_log VALUES (?,?,?,?,?,?)",tuple(event[k] for k in (
                    "obligation","source","state","reason","tick","receipt_id")))
    contract=Contract("poster-run-17",30,frozenset(case["policy"]))
    scope=tuple(scope_authority[s] for s in case["scope"])
    print(json.dumps(assess(path,contract,scope=scope,trusted_source="controller",
                            complete_decisions=case["decision_coverage"])))
"""


def run_adapter(transport, program, case):
    p = subprocess.run([sys.executable,"-B","-c",program],cwd=ROOT / transport,
                       text=True,input=json.dumps(case),capture_output=True,check=True)
    return json.loads(p.stdout)


def event(state, tick=30, reason="", id="x", job="poster-run-17"):
    return dict(obligation=job,source="controller",state=state,reason=reason,tick=tick,receipt_id=id)


def compare():
    valid = event("suppress", reason="policy")
    tests = [
        ("empty without a decision", dict(log=[]), "not_intentional_silence"),
        ("queued but unsent", dict(log=[event("queued")]), "not_intentional_silence"),
        ("deliberately suppressed", dict(log=[valid]), "intentional_silence"),
        ("same decision replayed", dict(log=[valid,valid]), "intentional_silence"),
        ("terminal decision on other operation", dict(log=[event("suppress",reason="policy",job="other")]), "not_intentional_silence"),
        ("compatible decision after cutoff", dict(log=[event("suppress",31,"policy")]), "not_intentional_silence"),
        ("actual effect before cutoff", dict(log=[valid], effects=[("target",29)]), "not_intentional_silence"),
        ("late effect does not alter cutoff", dict(log=[valid], effects=[("target",31)]), "intentional_silence"),
        ("only one authority covered", dict(log=[valid],scope=["target"]), "unknown"),
        ("decision log incomplete", dict(log=[valid],decision_coverage=False), "unknown"),
        ("reason not authorized", dict(log=[valid],policy=[]), "not_intentional_silence"),
        ("duplicate terminal intent with different IDs", dict(log=[valid,event("suppress",reason="policy",id="new")]), "invalid_evidence"),
        ("negative logical time", dict(log=[event("suppress",-1,"policy")]), "invalid_evidence"),
        ("missing suppression reason", dict(log=[event("suppress")]), "invalid_evidence"),
        ("conflicting terminal decisions", dict(log=[valid,event("send",id="new")]), "invalid_evidence"),
    ]
    report = []
    for label, options, expected in tests:
        case = dict({"effects":[],"scope":["target","other"],"policy":["policy"],
                     "decision_coverage":True}, **options)
        left, right = run_adapter("sqlite",SQLITE,case),run_adapter("jsonl",JSONL,case)
        truth = {"status": "invalid_evidence"} if expected == "invalid_evidence" else {
            "status":"ok", "silence":expected}
        if left != truth or right != truth:
            raise ValueError((label, left, right, truth))
        report.append(dict(control=label, **truth))
    return report


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))

