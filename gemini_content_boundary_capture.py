"""Capture complete local SDK conversion payloads; no client or inference."""
import json
import google.genai
from google.genai import _transformers
from gemini_content_boundary import adapt,accept
from gemini_content_boundary_native import part,dump


def capture():
    rows=[]
    for before in ("text","call","response"):
        for after in ("text","call","response"):
            for role in ("user","model"):
                a,ar=part(before,"before"); b,br=part(after,"after")
                mid={"role":role,"parts":[{"text":"explicit turn"}]}
                expected=[{"role":ar,"parts":[a]},mid,{"role":br,"parts":[b]}]
                source=[a,mid,b]
                raw=dump(_transformers.t_contents(source))
                fixed=dump(_transformers.t_contents(adapt(source)))
                if accept(expected,raw)["matched"] or not accept(expected,fixed)["matched"]:
                    raise ValueError("observed contract changed")
                rows.append({"id":f"{before}/{role}/{after}","approved":expected,
                             "unadapted":raw,"adapted":fixed})
    return {"sdk_version":google.genai.__version__,"rows":rows}


if __name__=="__main__":print(json.dumps(capture(),ensure_ascii=False,sort_keys=True))
