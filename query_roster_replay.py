"""Native offline compound-query serialization over invented filters."""
import itertools
import hashlib
import sys
import json
from query_roster_receipt import review

OPTIONS=([],[None],[""],["a+b","空"],[None,False,7],["x","x"])
def run():
    import openai
    from openai._qs import Querystring
    rows=[]
    for fmt,a,b in itertools.product(("comma","repeat","indices","brackets"),OPTIONS,OPTIONS):
        plan={"fields":[{"name":"a","format":fmt,"values":a},{"name":"marker","value":"ok"},
                        {"name":"b","format":fmt,"values":b}]}
        wire=Querystring(array_format=fmt).stringify({"a":a,"marker":"ok","b":b})
        result=review(plan,wire)
        wrong=[i for i,v in ((0,a),(2,b)) if fmt=="comma" and not any(x is not None for x in v)]
        assert result["match"]==(not wrong) and result["different_field_positions"]==wrong
        rows.append({"format":fmt,"a":a,"b":b,"wire":wire,**result})
    return {"openai":openai.__version__,"rows":rows}
def summarize(report):
    rows=report["rows"]
    return {"openai":report["openai"],"cases":len(rows),"matches":sum(r["match"] for r in rows),
            "rows_sha256":hashlib.sha256(json.dumps(rows,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf8")).hexdigest()}
if __name__=="__main__":
    report=run()
    print(json.dumps(summarize(report) if "--summary" in sys.argv else report,ensure_ascii=False,indent=2,sort_keys=True))
