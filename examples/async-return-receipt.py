"""A successful wait result does not identify settlement in a closed local fixture."""
import asyncio
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
MODES = ("settled", "suppressed-no-effect", "suppressed-commit", "cleared-no-effect")


async def case(database, mode):
    writer = sqlite3.connect(database)
    reader = sqlite3.connect(database)
    writer.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY, version TEXT)")
    writer.commit()
    started = asyncio.Event()
    gate = asyncio.Event()

    def commit():
        writer.execute("INSERT INTO effects(version) VALUES ('v2')")
        writer.commit()

    async def worker():
        if mode == "settled":
            commit()
            started.set()
            return "ok"
        started.set()
        try:
            await gate.wait()
            raise AssertionError("closed gate must not release")
        except asyncio.CancelledError:
            # Intentionally authored counterexample, NOT a recommended
            # application cancellation handler.
            if mode == "suppressed-commit":
                commit()
            if mode == "cleared-no-effect":
                asyncio.current_task().uncancel()
            return "ok"

    task = asyncio.create_task(worker())
    try:
        await started.wait()
        # In the settled case the task finished without another await.
        # All other workers reached the closed gate; no timer race.
        value = await asyncio.wait_for(task, timeout=0)
        assert task.done()
        rows = reader.execute("SELECT id, version FROM effects ORDER BY id").fetchall()
        export = {"complete": True, "effects": [
            {"authority": "synthetic-sqlite", "effectId": str(i), "matches": v == "v2"}
            for i, v in rows]}
        return {"result": value, "worker_done": task.done(),
                "worker_cancelled": task.cancelled(), "worker_cancelling": task.cancelling(),
                "receiver": export}
    finally:
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        writer.close()
        reader.close()


def replay():
    results = {}
    with TemporaryDirectory() as td:
        for mode in MODES:
            row = asyncio.run(case(Path(td) / f"{mode}.sqlite", mode))
            checked = subprocess.run(
                ["node", str(ROOT / "cli.mjs"), "receipt-summary", "-"],
                input=json.dumps(row["receiver"]), text=True, encoding="utf-8",
                capture_output=True, check=True, timeout=10)
            row["verdict"] = json.loads(checked.stdout)
            results[mode] = row
    return results


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
