"""Run the real CLI on a closed synthetic SQLite receiver, without SDKs."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = b"fictional accepted artifact v2"
REQUEST = b'{"operation":"demo","expectedChoices":1}'
sha = lambda value: hashlib.sha256(value).hexdigest()
APPROVED = {
    "stream": {"operation": "demo", "requestSha256": sha(REQUEST), "expectedChoices": 1},
    "receiver": {"authority": "local-example", "operation": "demo", "target": "inbox",
                 "payloadSha256": sha(PAYLOAD)},
}
# Each case specifies committed/rolled-back writes, archived stream observation,
# export truncation or duplicate observation, and the independent expected verdict.
CASES = [
    ("one_commit", [("inbox", PAYLOAD, True)], "iteration_returned", True, "full", 0, "yes"),
    ("same_effect_logged_twice", [("inbox", PAYLOAD, True)], "iteration_returned", True, "duplicate_log", 0, "yes"),
    ("rollback", [("inbox", PAYLOAD, False)], "iteration_returned", True, "full", 1, "no"),
    ("two_commits", [("inbox", PAYLOAD, True)] * 2, "iteration_returned", True, "full", 1, "no"),
    ("wrong_target", [("other", PAYLOAD, True)], "iteration_returned", True, "full", 1, "no"),
    ("wrong_payload", [("inbox", b"fictional stale artifact v1", True)], "iteration_returned", True, "full", 1, "no"),
    ("incomplete_export", [("inbox", PAYLOAD, True)] * 2, "iteration_returned", True, "partial", 1, "unknown"),
    ("interrupted_after_stop", [("inbox", PAYLOAD, True)], "iteration_failed", True, "full", 1, "yes"),
    ("returned_without_stop", [("inbox", PAYLOAD, True)], "iteration_returned", False, "full", 1, "yes"),
]


def replay(folder):
    approved = folder / "approved.json"
    raw = json.dumps(APPROVED, sort_keys=True, separators=(",", ":")).encode("utf8")
    approved.write_bytes(raw)
    pin = sha(raw)
    reports = []
    for name, writes, lifecycle, stop, coverage, expected_exit, expected_receiver in CASES:
        db = folder / (name + ".sqlite")
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY,target TEXT,payload BLOB)")
            conn.commit()
            for target, payload, commit in writes:
                conn.execute("INSERT INTO effects(target,payload) VALUES (?,?)", (target, payload))
                if commit:
                    conn.commit()
                else:
                    conn.rollback()
        # A fresh independent read after the writer closed; no use of
        # RETURNING, last_insert_rowid or request/attempt counts as evidence.
        with closing(sqlite3.connect(db)) as conn:
            rows = conn.execute("SELECT id,target,payload FROM effects ORDER BY id").fetchall()
        effects = [{"authority": "local-example", "operation": "demo",
                    "effectId": str(i), "target": target, "payloadSha256": sha(payload)}
                   for i, target, payload in rows]
        if coverage == "duplicate_log":
            effects += effects[:1]
        elif coverage == "partial":
            effects = effects[:1]
        receiver = {"complete": coverage != "partial", "operation": "demo", "effects": effects}
        observed = {"operation": "demo", "requestSha256": sha(REQUEST), "lifecycle": lifecycle,
                    "events": [{"index": 0, "finish_reason": "stop" if stop else None}]}
        eventfile = folder / (name + ".json")
        eventfile.write_text(json.dumps(observed), encoding="utf8")
        run = subprocess.run(["node", str(ROOT / "cli.mjs"), "stream-settlement-gate", str(approved),
                              str(eventfile), "-", "--require-contract-sha256", pin],
                             input=json.dumps(receiver), text=True, capture_output=True, timeout=15)
        if run.returncode != expected_exit:
            raise RuntimeError(f"{name}: unexpected CLI exit {run.returncode} {run.stderr}")
        report = json.loads(run.stdout)
        if (report["matched"] != (expected_exit == 0) or report["receiver"]["exactlyOnce"] != expected_receiver
                or report["contractSha256"] != pin or report["wireTerminationVerified"] or report["toolInvocations"] != 0
                or report["streamMatched"] != (lifecycle == "iteration_returned" and stop)):
            raise RuntimeError(f"{name}: unexpected verdict")
        reports.append({"case": name, "settled_rows": len(rows), "observations": len(effects),
                        "stream": report["streamMatched"], "receiver": report["receiver"]["exactlyOnce"],
                        "gate": report["matched"], "exit": run.returncode})
    if approved.read_bytes() != raw:
        raise RuntimeError("approved contract changed")
    return {"cases": reports, "native_receiver": "SQLite", "stream_evidence": "synthetic archived events",
            "live_requests": 0, "tool_invocations": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="handoff-try-") as tmp:
        report = replay(Path(tmp))
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"{'Case':29} {'Rows':>4} {'Stream':>7} {'Receiver':>9} {'Gate':>6}")
        for row in report["cases"]:
            print(f"{row['case']:29} {row['settled_rows']:4} {str(row['stream']):>7} {row['receiver']:>9} {('PASS' if row['gate'] else 'REJECT'):>6}")
        print("\n9 verified controls; 2 accepted. Actual temporary SQLite database; synthetic archived stream events. No API or dispatch.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
