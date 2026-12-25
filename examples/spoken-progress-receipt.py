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
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("invalid event")
        kind, t = event.get("type"), event.get("ms")
        if (not isinstance(kind, str) or kind not in FIELDS
                or set(event) != {"type", "ms", *FIELDS[kind]}
                or type(t) is not int or t < 0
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
    if any(start[k] > done[k] for k in start.keys() & done.keys()):
        raise ValueError("task ends before start")
    strict, tied = [], False
    if data["clock_aligned"] and final is not None:
        for report, (finding, report_at) in reports.items():
            if finding not in findings:
                continue
            task, verified_at = findings[finding]
            if task not in start or start[task] > verified_at:
                continue
            for played_at in audio.get(report, []):
                for other in start.keys() & done.keys():
                    if other == task:
                        continue
                    if verified_at <= report_at <= played_at <= final and start[other] <= played_at <= done[other]:
                        if verified_at < report_at < played_at < final and start[other] < played_at < done[other]:
                            strict.append((played_at, verified_at, report_at, final, done[other]))
                        else:
                            tied = True
    if strict:
        played, verified, report_at, final_at, other_done = min(strict)
        return {"verdict": "yes", "progress_opt_in": data["progress_opt_in"],
                "audio_after_verified_ms": played-verified,
                "audio_after_report_ms": played-report_at,
                "audio_before_final_ms": final_at-played,
                "audio_before_other_completion_ms": other_done-played}
    complete = data["complete"] and data["clock_aligned"] and final is not None
    return {"verdict": "no" if complete and not tied else "unknown",
            "progress_opt_in": data["progress_opt_in"]}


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
