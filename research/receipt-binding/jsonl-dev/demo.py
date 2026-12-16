"""Run a self-contained JSONL receipt qualification dev fixture."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from oracle import census
from qualify_full import qualify_full
from receiver import commit, create, export, seal


def run():
    with TemporaryDirectory() as d:
        root = Path(d) / "physical"
        export_path = Path(d) / "observation.jsonl"
        create(root)
        commit(root, "iris", "same", 29, version="v2")
        commit(root, "ochre", "same", 30, version="v1")
        commit(root, "ochre", "after", 31, version="v2")
        seal(root, 31)
        export(root, export_path, 30, replay=True)
        raw = export_path.read_bytes()
        good = qualify_full(root, raw, 30, replay=True)
        damaged = json.loads(raw)
        damaged["records"][1] = damaged["records"][0]
        try:
            qualify_full(root, json.dumps(damaged).encode("utf-8"), 30, replay=True)
        except ValueError:
            same_length_corruption_rejected = True
        else:
            raise AssertionError("the intentionally faulty export was qualified")
        return {"qualified": good, "bad_export_rejected": same_length_corruption_rejected,
                "physical_truth": census(root, 30)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
