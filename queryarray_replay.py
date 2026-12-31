"""Offline SDK query serialization; synthetic inputs only."""
import json
from urllib.parse import parse_qsl

def replay():
    import openai
    from openai._qs import Querystring
    cases=[[],[None],[None,None],[""],[None,"",None],["a"],["a","b"],["a",None,"b"],[0,False],[False],[" "]]
    rows=[]
    for fmt in ("comma","repeat","indices","brackets"):
        qs=Querystring(array_format=fmt)
        for values in cases:
            wire=qs.stringify({"a":values,"keep":"yes"})
            pairs=parse_qsl(wire,keep_blank_values=True)
            present=any(k=="a" or k.startswith("a[") for k,_ in pairs)
            want=any(v is not None for v in values)
            rows.append({"format":fmt,"values":values,"wire":wire,"present":present,"expected_present":want,"match":present==want})
    return {"openai":openai.__version__,"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,separators=(",",":")))
