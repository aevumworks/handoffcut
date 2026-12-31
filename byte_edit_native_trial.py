"""Fictional file edits through binary and universal-newline I/O."""
import json
from pathlib import Path
import tempfile

from byte_edit_receipt import digest, review


def replay():
    cases = []
    prefixes = ("", "雪", "🙂", "e\u0301")
    endings = (("\n", "\n"), ("\r\n", "\r\n"), ("\r\n", "\n"), ("\r", "\n"))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for prefix in prefixes:
            for first, second in endings:
                for tail in ("", "\n", "\r\n", "\r"):
                    original = (prefix + "header" + first + "TARGET" + second + "tail" + tail).encode("utf-8")
                    source = root / "source.txt"
                    source.write_bytes(original)
                    offset = original.index(b"TARGET")
                    plan = {"source_sha256": digest(original), "edits": [
                        {"offset": offset, "old_hex": b"TARGET".hex(), "new_hex": b"NEW".hex()}]}
                    expected = (prefix + "header" + first + "NEW" + second + "tail" + tail).encode("utf-8")
                    actual = root / "delivered.txt"
                    actual.write_bytes(source.read_bytes().replace(b"TARGET", b"NEW"))
                    binary = review(original, plan, actual.read_bytes())
                    with source.open("r", encoding="utf-8", newline=None) as f:
                        text = f.read()
                    with actual.open("w", encoding="utf-8", newline="\n") as f:
                        f.write(text.replace("TARGET", "NEW"))
                    delivered = actual.read_bytes()
                    naive = review(original, plan, delivered)
                    cases.append({"prefix": prefix, "first": first, "second": second, "tail": tail,
                                  "binary_match": binary["matched"], "text_match": naive["matched"],
                                  "display_lines_match": delivered.decode("utf-8").splitlines() == expected.decode("utf-8").splitlines(),
                                  "expected_sha256": digest(expected), "text_sha256": digest(delivered)})
                    assert original == source.read_bytes()
    return {"cases": cases}


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, indent=2))
