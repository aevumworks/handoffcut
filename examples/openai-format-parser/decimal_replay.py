"""Direct Python value-level decimal controls, no SDK or API."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from response_format_receipt import review
from test_response_decimal_receipt import CASES,FMT
rows=[]
for label,text,value,default,strict in CASES:
    a=review(FMT,FMT,text,value);b=review(FMT,FMT,text,value,exact_decimal=True)
    if a["matched"]!=default or b["matched"]!=strict:raise ValueError("unexpected receipt")
    rows.append({"case":label,"ordinary_match":a["matched"],"exact_mode_match":b["matched"],
                 "decimal_value_matches_raw":b["decimal_value_matches_raw"]})
print(json.dumps({"cases":rows},indent=2,sort_keys=True))
