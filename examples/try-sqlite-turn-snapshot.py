"""Show why a valid SQLite file can have incomplete committed turn history."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
ROWS = [(10, "first approved turn"), (20, "second approved turn")]
sha = lambda b: hashlib.sha256(b).hexdigest()


def check(condition, context):
    if not condition:
        raise RuntimeError(context)


def trial(root):
    # Declare the approved history separately from the received artifacts.
    plan = root / "approved.json"
    plan.write_text(json.dumps([dict(id=i, body_sha256=sha(v.encode("utf-8")))
                                for i, v in ROWS], separators=(",", ":")),
                    encoding="utf-8")
    pin = sha(plan.read_bytes())
    source = root / "source.sqlite"
    stale = root / "stale.sqlite"
    full = root / "complete.sqlite"
    with closing(sqlite3.connect(source)) as conn:
        check(conn.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal", "WAL")
        conn.execute("PRAGMA wal_autocheckpoint=0")
        conn.execute("CREATE TABLE turns(id INTEGER PRIMARY KEY,body TEXT NOT NULL)")
        conn.execute("INSERT INTO turns VALUES (?,?)", ROWS[0])
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        initial = sha(source.read_bytes())
        conn.execute("INSERT INTO turns VALUES (?,?)", ROWS[1])
        conn.commit()
        unchanged = sha(source.read_bytes()) == initial
        check(unchanged, "main-file hash changed during the fixture")
        check(conn.execute("SELECT id FROM turns ORDER BY id").fetchall() == [(10,), (20,)],
              "committed roster")
        shutil.copyfile(source, stale)
        with closing(sqlite3.connect(full)) as backup:
            conn.backup(backup)

    changed, extra = root / "changed.sqlite", root / "extra.sqlite"
    for target, sql in [(changed, "UPDATE turns SET body='different' WHERE id=20"),
                        (extra, "INSERT INTO turns VALUES(30,'extra turn')")]:
        shutil.copyfile(full, target)
        with closing(sqlite3.connect(target)) as conn:
            conn.execute(sql)
            conn.commit()
    cases = [
        ("stale_main_copy", stale, pin, 1, [20], [], []),
        ("complete_backup", full, pin, 0, [], [], []),
        ("same_count_changed_body", changed, pin, 1, [], [], [20]),
        ("extra_turn", extra, pin, 1, [], [30], []),
        ("missing_snapshot", root/"missing.sqlite", pin, 2, None, None, None),
        ("wrong_approval_pin", full, "0"*64, 2, None, None, None),
    ]
    reports = []
    for name, path, digest, code, missing, surplus, modified in cases:
        before = sha(path.read_bytes()) if path.exists() else None
        process = subprocess.run([sys.executable, "-O", "-S", "-B",
                                  str(ROOT/"sqlite_turn_snapshot_receipt.py"),
                                  str(plan), str(path), "--require-plan-sha256", digest],
                                 cwd=root, capture_output=True, text=True, timeout=10)
        check(process.returncode == code, name + ": unexpected exit")
        actual = json.loads(process.stdout) if code != 2 else {}
        expected = (missing, surplus, modified)
        check(tuple(actual.get(k) for k in ("missing_ids", "extra_ids", "changed_ids")) == expected,
              name + ": wrong roster")
        check(before == (sha(path.read_bytes()) if path.exists() else None), name + ": input changed")
        if code != 2:
            check(actual["matched"] == (code == 0) and actual["quick_check_ok"], name)
        reports.append(dict(case=name, exit=code, quick_check=actual.get("quick_check_ok"),
                            missing=missing, extra=surplus, changed=modified))
    return dict(main_file_hash_unchanged=unchanged, approved_turn_count=len(ROWS), cases=reports)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="turn snapshot trial 中文 ") as temp:
        print(json.dumps(trial(Path(temp)), indent=2, sort_keys=True))
