"""Two independent gates for a fictional caseless search and exact line delivery."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from candidate_line_receipt import bind
from exact_edit_span_receipt import review_delivery

def run(byteboundary):
    locator=Path(byteboundary)/"casefold_span_receipt.py"
    if hashlib.sha256(locator.read_bytes()).hexdigest()!="7bc2b249c3a4ffdf2934231a8c78acb69acd05e6726e98d98d2ada55e9ac2af6":raise ValueError("pinned locator mismatch")
    source="Straße report=old\r\nSTRASSE report=old\r\n🦤 done\r\n".encode()
    query=b"strasse";pin=hashlib.sha256(source).hexdigest()
    approved={"source_sha256":pin,"spans":[{"start":2,"end":2,"old_lines":["STRASSE report=old"]}]}
    delivery={"source_sha256":pin,"spans":[{**approved["spans"][0],"new_lines":["STRASSE report=new"]}]}
    with tempfile.TemporaryDirectory(prefix="casefold-handoff-") as td:
        p=Path(td);a=p/"source.txt";b=p/"query.txt";a.write_bytes(source);b.write_bytes(query)
        r=subprocess.run([sys.executable,"-S","-B",str(locator),str(a),str(b),"--require-source-sha256",pin],check=True,capture_output=True)
        search=json.loads(r.stdout)
        selected=[bind(source,query,search,i,approved) for i in range(len(search["spans"]))]
        good=source.replace(b"STRASSE report=old",b"STRASSE report=new")
        wrong=source.replace("Straße report=old".encode(),"Straße report=new".encode())
        both=good.replace("Straße report=old".encode(),"Straße report=new".encode())
        rows=[]
        for name,ordinal,out in [("exact-approved",1,good),("other-match",0,wrong),("correct-line-wrong-delivery",1,wrong),("extra-unapproved-change",1,both),("unchanged",1,source)]:
            span=selected[ordinal];file=review_delivery(source,delivery,out)
            rows.append({"case":name,"candidate_line":span["candidate_line"],"range_matches":span["matched"],"delivery_matches":file["matched"],"both_match":span["matched"] and file["matched"]})
        return {"search_hits":len(selected),"source_unchanged":a.read_bytes()==source,"cases":rows}
if __name__=="__main__":print(json.dumps(run(sys.argv[1]),indent=2,sort_keys=True))
