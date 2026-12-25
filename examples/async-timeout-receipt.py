"""Closed synthetic asyncio timeout/cancellation vs actual SQLite settlement."""
import argparse
import asyncio
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


async def case(database, mode):
    writer = sqlite3.connect(database)
    reader = sqlite3.connect(database)
    writer.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY, version TEXT)")
    writer.commit()
    started = asyncio.Event()
    release = asyncio.Event()

    def commit():
        writer.execute("INSERT INTO effects(version) VALUES ('v2')")
        writer.commit()

    async def worker():
        if mode == "commit-then-cancel":
            commit()
        started.set()
        await release.wait()
        if mode != "commit-then-cancel":
            commit()

    def export(complete):
        # This closed fixture has exactly one possible worker; the reader
        # inspects actual committed effects, not the parent task's log.
        rows = reader.execute("SELECT id, version FROM effects ORDER BY id").fetchall()
        return {"effects": [{"authority": "synthetic-sqlite", "effectId": str(i),
                             "matches": v == "v2"} for i, v in rows],
                "complete": complete}

    task = asyncio.create_task(worker())
    try:
        await started.wait()
        target = task if mode in ("cancel", "commit-then-cancel") else asyncio.shield(task)
        try:
            # The worker has reached the gate; it may already have settled.
            # Zero is deliberately immediate: no wall-clock scheduling flake.
            await asyncio.wait_for(target, timeout=0)
        except asyncio.TimeoutError:
            observed_timeout = True
        else:
            raise AssertionError("expected timeout at the closed gate")
        at_timeout = {"outer_timeout": observed_timeout,
                      "worker_done": task.done(),
                      "worker_cancelled": task.cancelled(),
                      "receiver": export(task.done())}
        if mode == "shield-cancel":
            task.cancel()
        release.set()
        try:
            await task
        except asyncio.CancelledError:
            pass
        after = {"worker_done": task.done(), "worker_cancelled": task.cancelled(),
                 "receiver": export(True)}
        return {"at_timeout": at_timeout, "after_settlement": after}
    finally:
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        writer.close()
        reader.close()


def verdict(export):
    result = subprocess.run(["node", str(ROOT / "cli.mjs"), "receipt-summary", "-"],
                            input=json.dumps(export), text=True, encoding="utf-8",
                            capture_output=True, check=True, timeout=10)
    return json.loads(result.stdout)


def replay():
    cases = {}
    with TemporaryDirectory() as td:
        for mode in ("cancel", "shield", "shield-cancel", "commit-then-cancel"):
            row = asyncio.run(case(Path(td) / f"{mode}.sqlite", mode))
            for phase in ("at_timeout", "after_settlement"):
                row[phase]["verdict"] = verdict(row[phase]["receiver"])
            cases[mode] = row
    expected = {
        "cancel": (("no", "no"), ("no", "no")),
        "shield": (("unknown", "unknown"), ("yes", "yes")),
        "shield-cancel": (("unknown", "unknown"), ("no", "no")),
        "commit-then-cancel": (("yes", "yes"), ("yes", "yes")),
    }
    for mode, row in cases.items():
        observed = tuple((row[phase]["verdict"]["exactlyOnce"],
                          row[phase]["verdict"]["atLeastOnce"])
                         for phase in ("at_timeout", "after_settlement"))
        if observed != expected[mode]:
            raise AssertionError("unexpected receipt verdict")
    return cases


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=("cancel", "shield", "shield-cancel", "commit-then-cancel"))
    p.add_argument("--phase", choices=("at_timeout", "after_settlement"), default="at_timeout")
    p.add_argument("--export-only", action="store_true")
    a = p.parse_args()
    if a.export_only and a.mode is None:
        p.error("--export-only requires --mode")
    if a.export_only:
        with TemporaryDirectory() as td:
            row = asyncio.run(case(Path(td) / "fixture.sqlite", a.mode))
            print(json.dumps(row[a.phase]["receiver"]))
    else:
        result = replay()
        print(json.dumps(result if a.mode is None else result[a.mode], indent=2))
