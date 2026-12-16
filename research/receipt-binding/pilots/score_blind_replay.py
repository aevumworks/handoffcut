"""Development probe: run a fresh scorer over one canonical observation at a time."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from blind_receipts import Receipt, project
from compare_blind_replay import JSONL, ROOT, SQLITE, read_case


def score_batch(payloads):
    """Only the stdin bytes vary at the scorer interface, not the invocation."""
    predictions = []
    with TemporaryDirectory() as directory:
        source = (ROOT / "blind_receipts.py").read_bytes()
        (Path(directory) / "score.py").write_bytes(source)
        for data in payloads:
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "score.py"],
                cwd=directory, env={}, close_fds=True, input=data,
                capture_output=True, check=True, timeout=10,
            )
            digest = sha256(data).hexdigest()
            replies = {f"{digest} {v}".encode(): v for v in ("yes", "no", "unknown")}
            lines = result.stdout.splitlines()
            if result.stderr or len(lines) != 1 or lines[0] not in replies:
                raise ValueError("scorer acknowledgement mismatch")
            predictions.append(replies[lines[0]])
    return predictions


def probe():
    # The driver receives labels and counts; neither is passed to the scorer.
    cases = [read_case(name, program, replay)
             for name, program in (("sqlite", SQLITE), ("jsonl", JSONL))
             for replay in (True, False)]
    payloads = [project([Receipt(**r) for r in case["observation"]], retain_identity=arm)
                for case in cases for arm in (False, True)]
    predictions = score_batch(payloads)
    if predictions != score_batch(payloads[::-1])[::-1]:
        raise ValueError("predictions changed under order reversal")
    counts = [case["physical_count"] for case in cases]
    if counts != [1, 2, 1, 2] or len(set(payloads[::2])) != 1:
        raise ValueError("matched native controls changed")
    if predictions[::2] != ["unknown"] * 4 or predictions[1::2] != ["yes", "no"] * 2:
        raise ValueError("unexpected development decisions")
    return {"physical_counts": counts, "masked": predictions[::2],
            "retained": predictions[1::2], "order_invariant_on_reversal": True}


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
