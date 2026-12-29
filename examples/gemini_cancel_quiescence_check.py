"""Score actual local scheduler trace, with no internet or AI API calls."""
from pathlib import Path
import json,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tool_quiescence_receipt import review

def replay(package):
    proc=subprocess.run(["node",str(Path(__file__).with_name("gemini-cancel-quiescence-native.mjs")),package],
                        check=True,capture_output=True,text=True,timeout=30)
    lines=proc.stdout.splitlines()
    if not lines or any(not line.startswith("[PolicyEngine.check]") for line in lines[:-1]):
        raise ValueError("unexpected native output")
    result=json.loads(lines[-1])
    for row in result["cases"]:
        row["receipt"]=review(row["events"],row["status"])
    assert len(result["cases"])==9
    assert sum(r["receipt"]["qualified"] for r in result["cases"])==3
    return result
if __name__=="__main__":print(json.dumps(replay(sys.argv[1]),sort_keys=True,indent=2))
