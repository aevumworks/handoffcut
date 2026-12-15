"""Independent physical state census. No exporter, observation, or scenario input."""
import json
from pathlib import Path


def census(root, cutoff):
    root = Path(root)
    high = json.loads((root / "sealed.jsonl").read_bytes())["through"]
    if type(cutoff) is not int or type(high) is not int or not 0 <= cutoff <= high:
        raise ValueError("unavailable horizon")
    effects = []
    for owner in ("iris", "ochre"):
        known, last = set(), -1
        with (root / (owner + ".jsonl")).open("rb") as journal:
            for raw in journal:
                if not raw.endswith(b"\n"):
                    raise ValueError("torn commit")
                entry = json.loads(raw)
                stamp, tick = entry["stamp"], entry["tick"]
                if (entry["job"] != "poster-run-17" or type(tick) is not int
                        or tick < 0 or tick < last or tick > high or not isinstance(stamp, str)
                        or not stamp or stamp in known):
                    raise ValueError("invalid physical state")
                known.add(stamp)
                last = tick
                if tick > cutoff:
                    continue
                effects.append([owner, stamp])
    return {"through": cutoff, "physical_count": len(effects), "effect_ids": sorted(effects)}
