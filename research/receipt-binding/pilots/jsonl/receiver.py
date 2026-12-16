"""One-operation, single-writer, offline JSONL receiver. No external services."""
import json
import os
import re
from pathlib import Path

OP = "poster-run-17"
STATIONS = ("iris", "ochre")


def _tick(t):
    if type(t) is not int or t < 0:
        raise ValueError("expected nonnegative integer tick")
    return t


def _stamp(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-z0-9_-]{1,48}", s):
        raise ValueError("bad station-local stamp")
    return s


def _write(path, obj, mode="x"):
    with path.open(mode, encoding="utf-8") as f:
        f.write(json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n")
        f.flush()
        os.fsync(f.fileno())


def create(root):
    root = Path(root)
    root.mkdir(parents=True)
    for station in STATIONS:
        (root / f"{station}.jsonl").touch(exist_ok=False)


def _rows(root, station):
    if station not in STATIONS:
        raise ValueError("unknown station")
    seen, last = set(), -1
    with (root / f"{station}.jsonl").open(encoding="utf-8") as f:
        for line in f:
            if not line.endswith("\n"):
                raise ValueError("incomplete journal record")
            rec = json.loads(line)
            if (not isinstance(rec, dict) or set(rec) not in ({"job", "stamp", "tick"}, {"job", "stamp", "tick", "version"})
                    or rec["job"] != OP or _stamp(rec["stamp"]) in seen
                    or _tick(rec["tick"]) < last):
                raise ValueError("invalid journal record")
            if "version" in rec:
                _stamp(rec["version"])
            seen.add(rec["stamp"])
            last = rec["tick"]
            yield rec


def commit(root, station, stamp, tick, version=None):
    """A successful append is ONE physical effect, never receipt re-delivery."""
    root = Path(root)
    if (root / "sealed.jsonl").exists():
        raise ValueError("sealed")
    _tick(tick)
    _stamp(stamp)
    for old in _rows(root, station):
        if old["stamp"] == stamp or tick < old["tick"]:
            raise ValueError("stamp reuse or clock regression")
    event = {"job": OP, "stamp": stamp, "tick": tick}
    if version is not None:
        event["version"] = _stamp(version)
    _write(root / f"{station}.jsonl", event, "a")
    return station, stamp


def seal(root, through):
    """Freeze both journals. No observations of a partially built world."""
    root = Path(root)
    _tick(through)
    if any(r["tick"] > through for s in STATIONS for r in _rows(root, s)):
        raise ValueError("seal precedes commit")
    _write(root / "sealed.jsonl", {"through": through})


def export(root, destination, cutoff, *, scope=STATIONS, history="full", replay=False):
    """Write a fresh, self-contained JSONL observation, not the oracle."""
    root = Path(root)
    bound = json.loads((root / "sealed.jsonl").read_text())["through"]
    if _tick(cutoff) > _tick(bound):
        raise ValueError("cutoff not sealed")
    if history not in ("full", "latest-only") or type(replay) is not bool:
        raise ValueError("bad export settings")
    if (not isinstance(scope, (list, tuple)) or not scope
            or any(s not in STATIONS for s in scope) or len(set(scope)) != len(scope)):
        raise ValueError("bad scope")
    rows = []
    for station in sorted(scope):
        matches = [r for r in _rows(root, station) if r["tick"] <= cutoff]
        if history == "latest-only":
            matches = matches[-1:]  # last append at this station at or before cutoff
        for r in matches:
            row = {"effect_id": [station, r["stamp"]], "committed_at": r["tick"]}
            if "version" in r:
                row["version"] = r["version"]
            rows.append(row)
    _write(Path(destination), {"operation": OP, "through": cutoff, "scope": sorted(scope),
                               "history": history, "records": rows * (2 if replay else 1)})
