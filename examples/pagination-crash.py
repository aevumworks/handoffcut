"""Local SQLite crash-point replay for a static paginated handoff.

Only synthetic rows in newly created temporary databases are used.
"""

from collections import Counter
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ITEMS = tuple("ABCDE")
PAGE_SIZE = 2
PROTOCOLS = ("cursor-first", "effects-first", "atomic-page")


def create(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE progress (cursor INTEGER NOT NULL)")
        db.execute("INSERT INTO progress VALUES (0)")
        db.execute("CREATE TABLE effects (item TEXT NOT NULL)")


def worker(path, protocol, crash_after):
    steps = 0

    def cut():
        if steps == crash_after:
            os._exit(23)

    def step(sql):
        nonlocal steps
        sql()
        steps += 1
        cut()

    cut()
    with sqlite3.connect(path) as db:
        pos = db.execute("SELECT cursor FROM progress").fetchone()[0]
        while pos < len(ITEMS):
            end = min(pos + PAGE_SIZE, len(ITEMS))
            page = ITEMS[pos:end]

            def advance():
                step(lambda: db.execute("UPDATE progress SET cursor=?", (end,)))

            def effects(commit_each):
                for item in page:
                    step(lambda: db.execute("INSERT INTO effects VALUES (?)", (item,)))
                    if commit_each:
                        step(db.commit)

            if protocol == "cursor-first":
                advance()
                step(db.commit)
                effects(True)
            elif protocol == "effects-first":
                effects(True)
                advance()
                step(db.commit)
            elif protocol == "atomic-page":
                effects(False)
                advance()
                step(db.commit)
            else:
                raise ValueError("unknown protocol")
            pos = end
    print(steps)


def run(path, protocol, crash_after=-1):
    return subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--worker", str(path),
         protocol, str(crash_after)], capture_output=True, text=True, check=False,
    )


def inspect(path):
    with sqlite3.connect(path) as db:
        cursor = db.execute("SELECT cursor FROM progress").fetchone()[0]
        counts = Counter(row[0] for row in db.execute("SELECT item FROM effects"))
    if cursor != len(ITEMS):
        raise RuntimeError("resume did not reach the terminal cursor")
    return {
        "missing": [item for item in ITEMS if counts[item] == 0],
        "duplicated": [item for item in ITEMS if counts[item] > 1],
    }


def experiment():
    results = {}
    with TemporaryDirectory(prefix="handoff-pagination-") as directory:
        root = Path(directory)
        for protocol in PROTOCOLS:
            baseline = root / f"{protocol}-baseline.db"
            create(baseline)
            normal = run(baseline, protocol)
            if normal.returncode != 0 or any(inspect(baseline).values()):
                raise RuntimeError(f"baseline failed: {normal.stderr}")
            steps = int(normal.stdout)
            cases = []
            for cut in range(steps + 1):
                path = root / f"{protocol}-{cut}.db"
                create(path)
                stopped = run(path, protocol, cut)
                if stopped.returncode != 23:
                    raise RuntimeError(f"expected a crash at step {cut}")
                resumed = run(path, protocol)
                if resumed.returncode != 0:
                    raise RuntimeError(f"resume failed: {resumed.stderr}")
                cases.append({"cut": cut, **inspect(path)})
            results[protocol] = {
                "crash_points": len(cases),
                "missing_cases": sum(bool(c["missing"]) for c in cases),
                "duplicate_cases": sum(bool(c["duplicated"]) for c in cases),
                "cases": cases,
            }
    expected = {"cursor-first": (17, 10, 0), "effects-first": (17, 0, 10),
                "atomic-page": (12, 0, 0)}
    for protocol, triple in expected.items():
        values = results[protocol]
        if tuple(values[k] for k in ("crash_points", "missing_cases", "duplicate_cases")) != triple:
            raise RuntimeError(f"unexpected fixture outcome for {protocol}")
    return results


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
    elif len(sys.argv) == 1:
        print(json.dumps(experiment(), indent=2))
    else:
        raise SystemExit("Run without arguments to replay the temporary fixture.")
