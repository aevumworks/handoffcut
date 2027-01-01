"""Inspect the declared xarray backend entry-point identity without loading plugins."""
import argparse
from importlib import metadata
import json


def review(name,distribution,target,entries=None):
    if any(type(v) is not str or not v or len(v)>256 for v in (name,distribution,target)):
        raise ValueError("explicit selected name, distribution and entry point required")
    if entries is None:
        entries=metadata.entry_points(group="xarray.backends")
    candidates=[]
    for ep in entries:
        if ep.name!=name:continue
        candidates.append({"name":ep.name,"distribution":ep.dist.name if ep.dist is not None else None,
                           "target":ep.value})
    candidates.sort(key=lambda r:(r["distribution"] or "",r["target"]))
    expected={"name":name,"distribution":distribution,"target":target}
    return {"matched":candidates==[expected],"expected":expected,
            "candidates":candidates,"plugins_loaded":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("name");p.add_argument("--distribution",required=True)
    p.add_argument("--target",required=True);a=p.parse_args()
    try:r=review(a.name,a.distribution,a.target)
    except (ValueError,OSError,TypeError,AttributeError):p.exit(2,"backend metadata unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])


if __name__=="__main__":
    raise SystemExit(main())
