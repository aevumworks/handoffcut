"""A settled asyncio queue is not an independently accepted batch of effects."""
import asyncio
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

APPROVED = {"A": b"fictional job A", "B": b"fictional job B"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def accepted(database):
    """Read an independent, closed receiver after all fixture workers settle."""
    with closing(sqlite3.connect(database)) as con:
        rows = con.execute("SELECT job, payload FROM deliveries ORDER BY rowid").fetchall()
    counts = Counter(job for job, _ in rows)
    missing = sorted(APPROVED.keys() - counts.keys())
    duplicate = sorted(job for job, n in counts.items() if n > 1)
    unexpected = sorted(counts.keys() - APPROVED.keys())
    changed = sorted({job for job, value in rows if job in APPROVED and value != APPROVED[job]})
    return {"receiver_count": len(rows), "missing": missing, "duplicate": duplicate,
            "unexpected": unexpected, "changed_payload": changed,
            "observed": [{"job": job, "payload_sha256": sha(value)} for job, value in rows],
            "matches": not (missing or duplicate or unexpected or changed)}


async def case(database, mode):
    with closing(sqlite3.connect(database)) as con:
        con.execute("CREATE TABLE deliveries(job TEXT NOT NULL, payload BLOB NOT NULL)")
        con.commit()
    queue = asyncio.Queue()
    queue.put_nowait(("A", APPROVED["A"]))
    queue.put_nowait(("A", APPROVED["A"]) if mode == "duplicate" else
                     ("B", b"wrong bytes") if mode == "changed" else
                     ("B", APPROVED["B"]))
    gate_reached = asyncio.Event()
    release = asyncio.Event()

    def commit(job, payload):
        with closing(sqlite3.connect(database)) as writer:
            writer.execute("INSERT INTO deliveries VALUES (?,?)", (job, payload))
            writer.commit()

    async def worker(stage):
        job, payload = await queue.get()
        try:
            if stage == "before":
                gate_reached.set()
                await release.wait()
            commit(job, payload)
            if stage == "after":
                gate_reached.set()
                await release.wait()
        finally:
            # This acknowledges queue accounting regardless of whether the
            # worker completed its intended effect. It is not a receipt.
            queue.task_done()

    await worker("normal")
    stage = "before" if mode == "cancel_before_commit" else "after" if mode == "cancel_after_commit" else "normal"
    task = asyncio.create_task(worker(stage))
    cancelled = False
    if stage != "normal":
        await asyncio.wait_for(gate_reached.wait(), timeout=5)
        task.cancel()
    try:
        await asyncio.wait_for(task, timeout=5)
    except asyncio.CancelledError:
        cancelled = True
    await asyncio.wait_for(queue.join(), timeout=5)
    return {"queue_size": queue.qsize(), "join_returned": True,
            "worker_settled": task.done(), "caller_cancelled": cancelled,
            "receipt": accepted(database)}


async def replay():
    with TemporaryDirectory(prefix="queue-join-") as tmp:
        modes = ("approved", "cancel_before_commit", "cancel_after_commit", "duplicate", "changed")
        return {mode: await case(Path(tmp) / (mode+".db"), mode) for mode in modes}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(replay()), indent=2, sort_keys=True))
