"""Cross-check one matched semantic failure in separate development transports."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def main():
    """Compare per-transport equality and physical cardinality, not raw IDs."""
    with TemporaryDirectory() as folder:
        jsonl_run = Path(folder) / "results"
        sqlite_report = json.loads(subprocess.check_output(
            [sys.executable, "-B", str(HERE / "sqlite" / "sqlite_receiver.py")]))
        subprocess.run([sys.executable, "-B", str(HERE / "jsonl" / "demo.py"), str(jsonl_run)],
                       check=True, stdout=subprocess.DEVNULL)
        single, double = sqlite_report["single"], sqlite_report["duplicate-v2"]
        sqlite_latest_equal = single["latest"] == double["latest"]
        sqlite_counts = [single["effects"], double["effects"]]
        view = lambda q: (jsonl_run / "exports" / (q + ".jsonl")).read_bytes()
        truth = lambda q: json.loads((jsonl_run / "oracle" / (q + ".json")).read_text())
        jsonl_latest_equal = view("q04") == view("q05")
        jsonl_counts = [truth(q)["physical_count"] for q in ("q04", "q05")]
        if not (sqlite_latest_equal and jsonl_latest_equal):
            raise SystemExit("Expected observation equality in both transports")
        if sqlite_counts != [1, 2] or jsonl_counts != [1, 2]:
            raise SystemExit("Unexpected physical-effect count")
        print(json.dumps({
            "SQLite": {"identical_latest": sqlite_latest_equal, "physical_counts": sqlite_counts},
            "JSONL": {"identical_latest": jsonl_latest_equal, "physical_counts": jsonl_counts}
        }, sort_keys=True))


if __name__ == "__main__":
    main()
