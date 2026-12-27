"""Independently qualify the already proposed #4563 one-line candidate."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import openai

HERE=Path(__file__).resolve().parent
REL=Path("lib/streaming/chat/_completions.py")
BEFORE=b'\n                            **choice.model_dump(exclude_unset=True, exclude={"delta"}),'
AFTER=b'\n                            **choice.model_dump(exclude_unset=True, exclude={"delta", "logprobs"}),'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run():
    if openai.__version__!="3.76.1":
        raise RuntimeError("requires installed SDK 3.76.1")
    original=Path(openai.__file__).resolve().parent
    source=original/REL
    old=source.read_bytes()
    if old.count(BEFORE)!=1:
        raise RuntimeError("candidate source anchor changed")
    new=old.replace(BEFORE,AFTER,1)
    baseline=subprocess.run([sys.executable,"-B",str(HERE/"logprob-sequence-replay.py")],
                            capture_output=True,check=True,timeout=40)
    base=json.loads(baseline.stdout)
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"openai"
        shutil.copytree(original,target,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        (target/REL).write_bytes(new)
        env=os.environ.copy()
        env["PYTHONPATH"]=str(Path(tmp))+os.pathsep+env.get("PYTHONPATH","")
        # Verify the exact source of the module in the separate process,
        # then run the same actual sync/async public API fixtures.
        check=subprocess.run([sys.executable,"-B","-c",
            "import hashlib; from pathlib import Path; import openai.lib.streaming.chat._completions as m; print(hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest())"],
            env=env,capture_output=True,check=True,timeout=20)
        assert check.stdout.decode().strip()==sha(new)
        q=subprocess.run([sys.executable,"-B",str(HERE/"logprob-sequence-replay.py"),"--expect-candidate"],
                         env=env,capture_output=True,check=True,timeout=40)
        fixed=json.loads(q.stdout)
    assert source.read_bytes()==old
    assert base["actual_mock_calls"]==fixed["actual_mock_calls"]==24
    comparisons={}
    for label,base_row in base["cases"].items():
        candidate=fixed["cases"][label]
        assert candidate["matches"]
        assert base_row["raw_counts"]==candidate["raw_counts"]
        assert base_row["raw_score_sums"]==candidate["raw_score_sums"]
        comparisons[label]={"baseline_matches":base_row["matches"],"candidate_matches":True,
                            "raw_counts_unchanged":True,"candidate_score_sums":candidate["final_score_sums"]}
    assert sum(r["baseline_matches"] for r in comparisons.values())==3
    return {"sdk":openai.__version__,"baseline_source_sha256":sha(old),"candidate_source_sha256":sha(new),
            "actual_mock_calls":48,"baseline_exact_layouts":3,"candidate_exact_layouts":6,
            "original_source_unchanged":True,"cases":comparisons,"network_requests":0}


if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
