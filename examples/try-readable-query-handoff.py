"""Run a complete offline JSON-in-Markdown → query-artifact handoff."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run_cli(script, *args):
    return subprocess.run([sys.executable, "-S", "-B", str(ROOT / script), *map(str, args)],
                          capture_output=True, timeout=20)


def trial():
    rows = []
    cases = [
        ("absent", "comma", [], b"", 0),
        ("blank", "comma", [""], b"tag=", 0),
        ("unicode-comma", "repeat", ["海,风", "", "a+b"], b"tag=%E6%B5%B7%2C%E9%A3%8E&tag=&tag=a%2Bb", 0),
        ("indexed-gap", "indices", [None, 9007199254740993, False], b"tag%5B1%5D=9007199254740993&tag%5B2%5D=false", 0),
        ("ambiguous-comma", "comma", ["a,b"], b"", 2),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        source, envelope, recovered, wire = (p / name for name in ("source.json", "delivery.md", "received.json", "query.txt"))
        for label, fmt, values, expected, code in cases:
            raw = (json.dumps({"name": "tag", "format": fmt, "values": values}, ensure_ascii=False, indent=2) + "\n").encode()
            pin = hashlib.sha256(raw).hexdigest()
            source.write_bytes(raw)
            enc = run_cli("markdown_json_envelope.py", source, "--require-source-sha256", pin)
            if enc.returncode != 0:
                raise RuntimeError(label + ": envelope generation failed")
            envelope.write_bytes(enc.stdout)
            dec = run_cli("markdown_json_envelope.py", envelope, "--decode", "--require-source-sha256", pin)
            if (dec.returncode, dec.stdout) != (0, raw):
                raise RuntimeError(label + ": exact JSON recovery failed")
            recovered.write_bytes(dec.stdout)
            result = run_cli("queryarray_codec.py", recovered, "--require-plan-sha256", pin)
            if (result.returncode, result.stdout) != (code, expected):
                raise RuntimeError(label + ": unexpected query output")
            outcome = {"case": label, "exact_source": True, "encode_exit": code}
            if code == 0:
                wire.write_bytes(result.stdout)
                valid = run_cli("queryarray_codec.py", recovered, "--require-plan-sha256", pin, "--verify", wire)
                if valid.returncode != 0 or not json.loads(valid.stdout)["match"]:
                    raise RuntimeError(label + ": receiver verification failed")
                wire.write_bytes(b"tag=unexpected")
                wrong = run_cli("queryarray_codec.py", recovered, "--require-plan-sha256", pin, "--verify", wire)
                if wrong.returncode != 1:
                    raise RuntimeError(label + ": altered query was accepted")
                outcome.update(query=expected.decode("ascii"), receiver_exit=0, altered_query_exit=1)
            # A newly generated document without the independently approved source digest must not replace the plan.
            other = run_cli("markdown_json_envelope.py", envelope, "--decode", "--require-source-sha256", "0"*64)
            if other.returncode != 2 or other.stdout:
                raise RuntimeError(label + ": incorrect external digest was accepted")
            outcome["wrong_pin_exit"] = other.returncode
            rows.append(outcome)
    return rows


if __name__ == "__main__":
    print(json.dumps(trial(), ensure_ascii=True, sort_keys=True, indent=2))
