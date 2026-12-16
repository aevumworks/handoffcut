"""Bracket local receiver visibility using observer timestamps, not sender labels."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic_ns, sleep


@dataclass(frozen=True)
class Sample:
    start: int
    end: int
    present: bool


def bracket(samples, deadline):
    """Conservative CLOSED interval for first visibility of one immutable effect."""
    if type(deadline) is not int:
        raise ValueError("deadline must be monotonic ns")
    lower = upper = previous_end = None
    for s in samples:
        if (type(s) is not Sample or type(s.start) is not int or type(s.end) is not int
                or s.start > s.end or type(s.present) is not bool
                or previous_end is not None and previous_end > s.start):
            raise ValueError("invalid observation chronology")
        previous_end = s.end
        if s.present:
            if upper is None:
                upper = s.end
        elif upper is not None:
            raise ValueError("immutable effect disappeared")
        else:
            lower = s.start
    if upper is None:
        result = "unobserved"
    elif upper <= deadline:
        result = "visible_by_cutoff"
    elif lower is not None and lower > deadline:
        result = "visible_after_cutoff"
    else:
        result = "boundary_unresolved"
    return lower, upper, result


def sleep_to(target):
    while (remaining := target - monotonic_ns()) > 0:
        sleep(remaining / 1_000_000_000)


def producer(path, backend, due):
    sleep_to(due)
    if backend == "sqlite":
        with closing(sqlite3.connect(path)) as db:
            db.execute("INSERT INTO inbox VALUES ('effect')")
            started = monotonic_ns()
            db.commit()
            finished = monotonic_ns()
    else:
        temp = path.with_suffix(".pending")
        with temp.open("x") as stream:
            json.dump({"effect":"effect"},stream)
            stream.flush()
            os.fsync(stream.fileno())
        started = monotonic_ns()
        os.replace(temp,path)
        finished = monotonic_ns()
    return started, finished


def reader(path, backend):
    start = monotonic_ns()
    if backend == "sqlite":
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
            present = db.execute("SELECT id FROM inbox WHERE id='effect'").fetchone() is not None
    else:
        try:
            value = json.loads(path.read_bytes())
        except FileNotFoundError:
            present = False
        else:
            if value != {"effect":"effect"}:
                raise ValueError("unexpected receiver record")
            present = True
    return Sample(start,monotonic_ns(),present)


def run(seconds):
    if not math.isfinite(seconds) or not .1 <= seconds <= 120:
        raise ValueError("seconds must be between 0.1 and 120")
    span = int(seconds * 1_000_000_000)
    # Eight jobs share one predeclared epoch. The straddle lane deliberately
    # withholds a near-boundary observation; writer timestamps are never read.
    cases = {
        "early":(.45,[.72,1.30],"before","visible_by_cutoff"),
        "sparse_early":(.91,[.72,1.30],"before","boundary_unresolved"),
        "sparse_late":(1.16,[.72,1.30],"after","boundary_unresolved"),
        "late":(1.16,[1.06,1.30],"after","visible_after_cutoff"),
    }
    with TemporaryDirectory() as name, ThreadPoolExecutor(max_workers=8) as pool:
        folder = Path(name)
        jobs = []
        for backend in ("sqlite","atomic_file"):
            for label,(due,points,expected_side,expected) in cases.items():
                path = folder / f"{backend}-{label}"
                if backend == "sqlite":
                    with closing(sqlite3.connect(path)) as db:
                        db.execute("CREATE TABLE inbox(id TEXT PRIMARY KEY)")
                jobs.append((backend,label,path,due,points,expected_side,expected,[reader(path,backend)]))
        epoch = monotonic_ns()
        deadline = epoch + span
        tasks, observations = [], []
        for backend,label,path,due,points,_,_,samples in jobs:
            tasks.append(pool.submit(producer,path,backend,epoch+int(due*span)))
            observations.extend((p,backend,label,path,samples) for p in points)
        for p,backend,label,path,samples in sorted(observations,key=lambda row:row[0]):
            sleep_to(epoch+int(p*span))
            samples.append(reader(path,backend))
        report, writer_audit = [], []
        for (_,label,_,_,_,expected_side,expected,_),task in zip(jobs,tasks):
            started,finished = task.result()
            side = "before" if finished < deadline else "after" if started > deadline else "unresolved"
            writer_audit.append({"fixture":label,"observed_call_side":side,
                                 "planned_side_observed":side == expected_side,
                                 "native_call_rel_cutoff_ns":[started-deadline,finished-deadline]})
        for backend,label,_,_,_,_,expected,samples in jobs:
            lo,hi,outcome = bracket(samples,deadline)
            report.append({"backend":backend,"fixture":label,"outcome":outcome,
                           "planned_outcome_observed":outcome == expected,
                           "interval_rel_cutoff_ns":[v-deadline if v is not None else None for v in (lo,hi)]})
        for observation,audit in zip(report,writer_audit):
            audit["backend"] = observation["backend"]
        return {"clock":"single-process local monotonic ns", "deadline_seconds":seconds,
                "observer_only":report, "separate_development_writer_audit":writer_audit}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seconds",type=float,default=.8)
    args = p.parse_args()
    print(json.dumps(run(args.seconds),indent=2))


if __name__ == "__main__":
    main()
