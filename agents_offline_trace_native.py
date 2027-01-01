"""Public SDK local scripted model, fresh children with synthetic proxy only."""
import json
import subprocess
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from agents_offline_trace_receipt import roster,review

def run(key):
    p=subprocess.run([sys.executable,"-B",str(Path(__file__).with_name("agents_offline_trace_worker.py")),*key],capture_output=True,text=True,timeout=30,check=True)
    return json.loads(p.stdout)

def capture():
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(run,roster()))
    r=review(rows)
    assert r["no_network_attempts"]
    return rows
if __name__=="__main__":print(json.dumps(capture(),indent=2,sort_keys=True))
