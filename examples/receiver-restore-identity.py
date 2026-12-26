"""Synthetic historical receipt identity after restoring a SQLite snapshot."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def summarize(rows):
    export = {"complete": True, "effects": rows}
    proc = subprocess.run(["node", str(ROOT / "cli.mjs"), "receipt-summary", "-"],
                          input=json.dumps(export), text=True, encoding="utf-8",
                          capture_output=True, check=True, timeout=10)
    return json.loads(proc.stdout)


def replay_case(folder, mode):
    db = folder / f"{mode}.sqlite"
    backup_db = folder / f"{mode}-snapshot.sqlite"
    history = []
    writer = sqlite3.connect(db)
    checkpoint = sqlite3.connect(backup_db)
    try:
        writer.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY AUTOINCREMENT, version TEXT)")
        writer.commit()
        # Snapshot before either fictional receiver commit.
        writer.backup(checkpoint)

        def observe(epoch, effect_id):
            with closing(sqlite3.connect(db)) as reader:
                match = reader.execute("SELECT version FROM effects WHERE id=?", (effect_id,)).fetchone()
            if match != ("v2",):
                raise AssertionError("committed row not independently visible")
            # Independent observer history is deliberately outside the
            # restored receiver's database. Its scope is historical commits.
            history.append({"epoch": epoch, "id": str(effect_id), "matches": True})

        def commit(epoch):
            effect_id = writer.execute("INSERT INTO effects(version) VALUES ('v2')").lastrowid
            writer.commit()
            observe(epoch, effect_id)
            return effect_id

        first = commit(0)
        if mode == "replayed-observation":
            observe(0, first)
        elif mode == "continuous":
            commit(0)
        elif mode == "restored":
            checkpoint.backup(writer)
            if writer.execute("SELECT COUNT(*) FROM effects").fetchone()[0] != 0:
                raise AssertionError("snapshot did not restore the pre-insert state")
            commit(1)
        else:
            raise ValueError("unknown fixture")
        with closing(sqlite3.connect(db)) as reader:
            current = reader.execute("SELECT id, version FROM effects ORDER BY id").fetchall()
    finally:
        writer.close()
        checkpoint.close()

    reused = [{"authority": "synthetic-receiver", "effectId": r["id"],
               "matches": r["matches"]} for r in history]
    scoped = [{"authority": f"synthetic-receiver/epoch-{r['epoch']}",
               "effectId": r["id"], "matches": r["matches"]} for r in history]
    # Current-state scope is different: it only asks about rows in the
    # final snapshot, not the full history of committed operations.
    present = [{"authority": "current-snapshot", "effectId": str(i), "matches": v == "v2"}
               for i, v in current]
    return {"observations": history, "current_count": len(current),
            "historical_unscoped": summarize(reused),
            "historical_epoch_scoped": summarize(scoped),
            "current_snapshot": summarize(present)}


def replay():
    with TemporaryDirectory() as td:
        return {mode: replay_case(Path(td),mode)
                for mode in ("replayed-observation", "continuous", "restored")}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
