"""Project actual source export into count-only acceptance evidence."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from gemini_markdown_tool_receipt import compare
rows=[]
for row in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")):
    result=compare(row["history"],row["markdown"])
    expected=row["case"] in {"separate","split_text","safe_separator"}
    if result["matched"]!=expected:raise ValueError("unexpected pinned result")
    if row["case"]=="split_text" and "One sentence." not in row["markdown"]:raise ValueError("text fragment control changed")
    rows.append({"case":row["case"],**result})
if len(rows)!=6:raise ValueError("incomplete native replay")
print(json.dumps({"cases":rows},indent=2,sort_keys=True))
