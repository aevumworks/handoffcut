"""Actual asyncio aggregation failure vs observed sibling receiver settlement."""
import asyncio
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


async def case(database, strategy, early):
    writer, reader = sqlite3.connect(database), sqlite3.connect(database)
    writer.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY, version TEXT)")
    writer.commit()
    started, release = asyncio.Event(), asyncio.Event()

    async def survivor():
        if not early:
            started.set()
            await release.wait()
        writer.execute("INSERT INTO effects(version) VALUES ('v2')")
        writer.commit()
        if early:
            started.set()

    async def failure():
        await started.wait()
        raise RuntimeError("fictional sibling failure")

    def observe(task):
        rows = reader.execute("SELECT id,version FROM effects ORDER BY id").fetchall()
        return {"worker_done":task.done(),"worker_cancelled":task.cancelled(),
                "receiver":{"effects":[{"authority":"synthetic-sqlite","effectId":str(i),
                                        "matches":v=="v2"} for i,v in rows],
                            "complete":task.done()}}

    task = None
    try:
        if strategy == "gather":
            task = asyncio.create_task(survivor())
            try:
                await asyncio.gather(task,failure())
            except RuntimeError as exc:
                aggregate = type(exc).__name__
        elif strategy == "taskgroup":
            try:
                async with asyncio.TaskGroup() as group:
                    task = group.create_task(survivor())
                    group.create_task(failure())
            except ExceptionGroup as exc:
                if len(exc.exceptions)!=1 or not isinstance(exc.exceptions[0],RuntimeError):
                    raise
                aggregate=type(exc).__name__
        else:
            raise ValueError("unknown strategy")
        at_failure=observe(task)
        release.set()
        try:
            await task
        except asyncio.CancelledError:
            pass
        return {"aggregate_exception":aggregate,"at_failure":at_failure,
                "after_settlement":observe(task)}
    finally:
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        writer.close()
        reader.close()


def verdict(export):
    cp=subprocess.run(["node",str(ROOT/"cli.mjs"),"receipt-summary","-"],
                      input=json.dumps(export),text=True,encoding="utf-8",
                      capture_output=True,check=True,timeout=10)
    return json.loads(cp.stdout)


def replay():
    result={}
    with TemporaryDirectory() as td:
        for strategy in ("gather","taskgroup"):
            for early in (False,True):
                name=strategy+("-committed" if early else "-pending")
                row=asyncio.run(case(Path(td)/(name+".sqlite"),strategy,early))
                for phase in ("at_failure","after_settlement"):
                    row[phase]["verdict"]=verdict(row[phase]["receiver"])
                result[name]=row
    return result


if __name__ == "__main__":
    print(json.dumps(replay(),indent=2))
