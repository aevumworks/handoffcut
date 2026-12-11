"""Download only the public DC-Bench text fixtures used in the study."""

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

REV = "52512929c51b722a80d0b452dd6af67c07d3f8c7"
ROOT = "https://huggingface.co/datasets/dc-bench-memory/dc-bench/resolve/" + REV + "/"
DOMAINS = "carousel deskflow gatefold northwind pocketflow railplan retaildesk tabletop".split()
PARTS = ["mem", "step_arms", "history_budget_2k_arms", "ledger_events_arms", "arms"]


def fetch(item):
    domain, part = item
    name = f"{domain}_release_{part}.jsonl"
    dest = folder / name
    if dest.exists():
        data = dest.read_bytes()
    else:
        with urlopen(ROOT + domain + "/" + name, timeout=90) as response:
            data = response.read()
    lines = data.splitlines()
    assert len(lines) == (100 if part == "mem" else 200), name
    for line in lines:
        json.loads(line)
    if not dest.exists():
        dest.write_bytes(data)
    return name, hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, digest in pool.map(fetch, [(d, p) for p in PARTS for d in DOMAINS]):
            print(digest, name, flush=True)
