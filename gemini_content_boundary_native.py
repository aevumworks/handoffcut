"""Offline actual SDK conversion vs independent intended turn roster."""
import copy
import json
from google.genai import types,_transformers
from gemini_content_boundary import accept,adapt


def dump(rows):
    return [{"role":c.role,"parts":[p.model_dump(mode="json",exclude_none=True)
                                  for p in c.parts]} for c in rows]


def part(kind,tag):
    if kind=="text":return {"text":tag},"user"
    if kind=="call":return {"function_call":{"name":"lookup","args":{"id":tag}}},"model"
    return {"function_response":{"name":"lookup","response":{"value":tag}}},"user"


def replay():
    results=[]
    for before in ("text","call","response"):
        for after in ("text","call","response"):
            for role in ("user","model"):
                a,ar=part(before,"before"); b,br=part(after,"after")
                middle={"role":role,"parts":[{"text":"explicit turn"}]}
                source=[a,middle,b];snapshot=copy.deepcopy(source)
                expected=[{"role":ar,"parts":[a]},middle,{"role":br,"parts":[b]}]
                raw=accept(expected,dump(_transformers.t_contents(source)))
                corrected=accept(expected,dump(_transformers.t_contents(adapt(source))))
                typed=accept(expected,dump(_transformers.t_contents(
                    [types.Part.model_validate(a),types.Content.model_validate(middle),types.Part.model_validate(b)])))
                if source!=snapshot or not typed["matched"] or not corrected["matched"]:
                    raise ValueError("independent turn contract failed")
                results.append({"before":before,"after":after,"role":role,
                                "native_matches":raw["matched"],"adapted_matches":corrected["matched"]})
    # Adjacent loose part grouping must remain as in the underlying SDK.
    source=["one","two",{"role":"model","parts":[{"text":"mid"}]},"three","four"]
    expected=[{"role":"user","parts":[{"text":"one"},{"text":"two"}]},
              source[2],{"role":"user","parts":[{"text":"three"},{"text":"four"}]}]
    if not accept(expected,dump(_transformers.t_contents(adapt(source))))["matched"]:
        raise ValueError("adjacent loose parts contract failed")
    for invalid in ({"role":"system","parts":[{"text":"x"}]},{"role":"user","parts":[]},{"role":"user"}):
        try:adapt([invalid])
        except ValueError:pass
        else:raise ValueError("ambiguous explicit turn accepted")
    return results


if __name__=="__main__":print(json.dumps(replay(),sort_keys=True))
