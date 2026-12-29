import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from exact_edit_span_receipt import review
out=[]
for row in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")):
    source=row["source"].encode();old=row["old"].split("\n")
    plan={"source_sha256":hashlib.sha256(source).hexdigest(),"spans":[{"start":2,"end":1+len(old),"old_lines":old}]}
    r=review(source,plan,row["observed"])
    if r["matched"]!=(row["case"]=="exact"):raise ValueError("unexpected acceptance")
    if row["changed"]!=(row["case"]!="unrelated"):raise ValueError("unexpected native selection")
    out.append({"case":row["case"],"native_selected":row["changed"],"receipt":r})
if len(out)!=8:raise ValueError("incomplete fixture")
print(json.dumps({"cases":out},sort_keys=True,indent=2))
