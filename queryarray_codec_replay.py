"""SDK/codec comparison with synthetic arrays; no client or HTTP request."""
from itertools import product
import json
from queryarray_codec import encode,verify

def replay():
    import openai
    from openai._qs import Querystring
    values=(None,"",False,0,"猫","a b","a,b")
    rows=[]
    for fmt in ("comma","repeat","brackets","indices"):
        qs=Querystring(array_format=fmt)
        native=codec=refused=total=0
        for length in range(4):
            for data in product(values,repeat=length):
                p={"name":"item","format":fmt,"values":list(data)}
                wire=qs.stringify({"item":list(data)})
                total+=1
                try:
                    corrected=encode(p)
                except ValueError:
                    if fmt!="comma" or "a,b" not in data:raise
                    refused+=1;continue
                native+=int(verify(p,wire)["match"])
                codec+=int(verify(p,corrected)["match"])
        rows.append({"format":fmt,"native_calls":total,"native_match":native,"codec_match":codec,"ambiguous_refused":refused})
    return {"openai":openai.__version__,"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,separators=(",",":")))
