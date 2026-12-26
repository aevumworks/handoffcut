"""A cancelled asyncio wrapper does not necessarily stop its executor thread."""
import asyncio
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor, CancelledError
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import threading

ROOT=Path(__file__).resolve().parents[1]


def verdict(receipt):
    result=subprocess.run(["node",str(ROOT/"cli.mjs"),"receipt-summary","-"],
                          input=json.dumps(receipt),text=True,capture_output=True,check=True,timeout=10)
    return json.loads(result.stdout)


def export(database,complete):
    with closing(sqlite3.connect(database)) as reader:
        rows=reader.execute("SELECT id, version FROM effects ORDER BY id").fetchall()
    return {"complete":complete,"effects":[{"authority":"synthetic-sqlite","effectId":str(i),
                                            "matches":v=="v2"} for i,v in rows]}


async def case(database,mode):
    with closing(sqlite3.connect(database)) as initial:
        initial.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY, version TEXT)")
        initial.commit()
    started=threading.Event()
    occupying=threading.Event()
    release=threading.Event()

    def commit():
        with closing(sqlite3.connect(database)) as writer:
            writer.execute("INSERT INTO effects(version) VALUES ('v2')")
            writer.commit()

    def work():
        if mode=="committed_before_cancel":commit()
        started.set()
        if not release.wait(10):raise RuntimeError("fixture release unavailable")
        if mode in ("queued","running_commit"):commit()

    def blocker():
        occupying.set()
        if not release.wait(10):raise RuntimeError("fixture blocker not released")

    with ThreadPoolExecutor(max_workers=1) as executor:
        try:
            if mode=="queued":
                occupant=executor.submit(blocker)
                if not occupying.wait(5):raise RuntimeError("blocked worker not started")
            inner=executor.submit(work)
            outer=asyncio.wrap_future(inner)
            if mode!="queued":
                if not started.wait(5):raise RuntimeError("worker not started")
            elif started.is_set():
                raise AssertionError("queued worker unexpectedly started")
            accepted=outer.cancel()
            try:
                await outer
            except asyncio.CancelledError:
                caller_cancelled=True
            else:
                raise AssertionError("caller cancellation unavailable")
            # Allow the asyncio cancellation callback to reach the underlying
            # concurrent Future while all actual workers remain at gates.
            await asyncio.sleep(0)
            at_cancel={"cancel_return":accepted,"caller_cancelled_error":caller_cancelled,
                       "wrapper_done":outer.done(),"wrapper_cancelled":outer.cancelled(),
                       "worker_started":started.is_set(),"inner_done":inner.done(),
                       "inner_cancelled":inner.cancelled(),
                       "receiver":export(database,inner.done())}
            if not (accepted and outer.done() and outer.cancelled()
                    and inner.cancelled()==(mode=="queued")):
                raise AssertionError("unexpected closed fixture cancellation")
            release.set()
            try:
                inner.result(timeout=5)
            except CancelledError:
                if mode!="queued":raise
            if mode=="queued":occupant.result(timeout=5)
            after={"inner_done":inner.done(),"inner_cancelled":inner.cancelled(),
                   "worker_started":started.is_set(),"receiver":export(database,True)}
            return {"at_cancel":at_cancel,"after_settlement":after}
        finally:
            release.set()


def replay():
    expected={"queued":(("no","no"),("no","no")),
              "running_no_commit":(("unknown","unknown"),("no","no")),
              "running_commit":(("unknown","unknown"),("yes","yes")),
              "committed_before_cancel":(("unknown","yes"),("yes","yes"))}
    rows={}
    with TemporaryDirectory() as folder:
        for mode,values in expected.items():
            observation=asyncio.run(case(Path(folder)/f"{mode}.sqlite",mode))
            for phase,pair in zip(("at_cancel","after_settlement"),values):
                state=observation[phase]
                state["verdict"]=verdict(state["receiver"])
                if (state["verdict"]["exactlyOnce"],state["verdict"]["atLeastOnce"])!=pair:
                    raise AssertionError((mode,phase,state["verdict"]))
            rows[mode]=observation
    return rows


if __name__=="__main__":print(json.dumps(replay(),indent=2))
