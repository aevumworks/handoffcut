"""Replay complete, previously captured Gemini local SDK payloads without SDK."""
import hashlib
import json
from pathlib import Path
from gemini_content_boundary import accept

ROOT=Path(__file__).resolve().parent
CAPTURES=("gemini-content-full-3111.json","gemini-content-full-3120.json")
EXPECTED_IDS={f"{a}/{role}/{b}" for a in ("text","call","response")
              for b in ("text","call","response") for role in ("user","model")}


def trial():
    results=[]
    for file in CAPTURES:
        raw=(ROOT/file).read_bytes()
        capture=json.loads(raw)
        if {r["id"] for r in capture["rows"]}!=EXPECTED_IDS or len(capture["rows"])!=len(EXPECTED_IDS):
            raise ValueError("capture roster changed")
        for row in capture["rows"]:
            native=accept(row["approved"],row["unadapted"])
            corrected=accept(row["approved"],row["adapted"])
            if native["matched"] or not corrected["matched"]:
                raise ValueError("unexpected delivery verdict")
        results.append({"version":capture["sdk_version"],"capture_sha256":hashlib.sha256(raw).hexdigest(),
                        "incorrect_native":len(capture["rows"]),"accepted_adapted":len(capture["rows"])})
    return results


if __name__=="__main__":print(json.dumps(trial(),sort_keys=True))
