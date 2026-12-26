"""Score independently observed early spoken progress in one normalized trial."""
import argparse
import json
from pathlib import Path

FIELDS = {
    "task_started": ("task",), "task_done": ("task",),
    "finding_verified": ("finding", "task"),
    "working_report": ("report", "finding"),
    "audio_started": ("report",), "audio_queued": ("report",),
    "final_report": (),
}


def audit(data):
    if not isinstance(data, dict) or set(data) != {"complete", "clock_aligned", "progress_opt_in", "events"}:
        raise ValueError("invalid trial fields")
    if (type(data["complete"]) is not bool or type(data["clock_aligned"]) is not bool
            or data["progress_opt_in"] is not None and type(data["progress_opt_in"]) is not bool):
        raise ValueError("invalid evidence assertions")
    events = data["events"]
    if not isinstance(events, list) or len(events) > 4096:
        raise ValueError("invalid event count")
    start, done, findings, reports, audio = {}, {}, {}, {}, {}
    final = None
    bounded = False
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("invalid event")
        kind = event.get("type")
        if not isinstance(kind, str) or kind not in FIELDS:
            raise ValueError("invalid event type")
        base = {"type", *FIELDS[kind]}
        if set(event) == base | {"ms"}:
            t = (event["ms"], event["ms"])
        elif set(event) == base | {"earliest_ms", "latest_ms"}:
            t = (event["earliest_ms"], event["latest_ms"])
            bounded = True
        else:
            raise ValueError("invalid event fields")
        if (any(type(v) is not int or v < 0 for v in t) or t[0] > t[1]
                or any(not isinstance(event[k], str) or not event[k] for k in FIELDS[kind])):
            raise ValueError("invalid event fields")
        if kind == "final_report":
            if final is not None:
                raise ValueError("duplicate final")
            final = t
        elif kind in ("task_started", "task_done"):
            mapping = start if kind == "task_started" else done
            if event["task"] in mapping:
                raise ValueError("duplicate task event")
            mapping[event["task"]] = t
        elif kind == "finding_verified":
            if event["finding"] in findings:
                raise ValueError("duplicate finding")
            findings[event["finding"]] = (event["task"], t)
        elif kind == "working_report":
            if event["report"] in reports:
                raise ValueError("duplicate working report")
            reports[event["report"]] = (event["finding"], t)
        elif kind == "audio_started":
            audio.setdefault(event["report"], []).append(t)
        # A synthesized or queued audio chunk is not a playback event.
    if any(start[k][0] > done[k][1] for k in start.keys() & done.keys()):
        raise ValueError("task ends before start")
    strict, possible = [], False
    if data["clock_aligned"] and final is not None:
        for report, (finding, report_at) in reports.items():
            if finding not in findings:
                continue
            task, verified_at = findings[finding]
            if task not in start:
                continue
            for played_at in audio.get(report, []):
                for other in start.keys() & done.keys():
                    if other == task:
                        continue
                    # The existing source-task start edge is weak; all five
                    # report/playback/other-task/final edges must be strict.
                    edges = ((verified_at, report_at), (report_at, played_at),
                             (played_at, final), (start[other], played_at),
                             (played_at, done[other]))
                    if start[task][1] <= verified_at[0] and all(a[1] < b[0] for a,b in edges):
                        strict.append((played_at, verified_at, report_at, final, done[other]))
                    elif weak_chain_possible(start[task], verified_at, report_at,
                                             played_at, start[other], done[other], final):
                        possible = True
    if strict:
        played, verified, report_at, final_at, other_done = min(strict)
        pairs = {"audio_after_verified_ms": (verified, played),
                 "audio_after_report_ms": (report_at, played),
                 "audio_before_final_ms": (played, final_at),
                 "audio_before_other_completion_ms": (played, other_done)}
        result = {"verdict": "yes", "progress_opt_in": data["progress_opt_in"]}
        for name,(a,b) in pairs.items():
            result[name+"_bounds" if bounded else name] = [b[0]-a[1], b[1]-a[0]] if bounded else b[0]-a[0]
        return result
    complete = data["complete"] and data["clock_aligned"] and final is not None
    return {"verdict": "no" if complete and not possible else "unknown",
            "progress_opt_in": data["progress_opt_in"]}


def weak_chain_possible(source_start, verified, report, played, other_start, other_done, final):
    # Choose the earliest feasible value at each node in the weak DAG.
    # Later choices cannot improve the ability to fit either successor.
    v = max(source_start[0], verified[0])
    if v > verified[1]:
        return False
    r = max(v, report[0])
    if r > report[1]:
        return False
    p = max(r, played[0], other_start[0])
    return p <= min(played[1], other_done[1], final[1])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.trace.stat().st_size > 1024*1024:
            raise ValueError("trace too large")
        result = audit(json.loads(args.trace.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
