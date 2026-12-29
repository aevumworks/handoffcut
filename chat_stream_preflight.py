"""Preflight an explicitly projected effective chat streaming configuration.

Only admission of the streamed-argument/automatic-local-call combination;
never an authorization to execute a tool or a partial-argument assembler.
"""
import argparse
import hashlib
import json
from pathlib import Path

MAX_BYTES=65536

def review(config):
    if type(config) is not dict or set(config)!={"streamed_arguments","afc_disabled","max_remote_calls","local_callable_tools"}:
        raise ValueError("explicit effective configuration projection required")
    stream,disabled,limit,local=(config[x] for x in ("streamed_arguments","afc_disabled","max_remote_calls","local_callable_tools"))
    if any(type(v) is not bool for v in (stream,disabled,local)) or (
        limit is not None and (type(limit) is not int or not -(2**31)<=limit<2**31)
    ):raise ValueError("unsupported projection")
    active=not disabled and (limit is None or limit>0) and local
    incompatible=stream and active
    return {"matched":not incompatible,"local_afc_active":active,"streamed_arguments":stream,
            "reason":"partial_arguments_with_local_afc" if incompatible else "no_selected_conflict",
            "tool_execution_authorized":False}

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate config key")
        out[k]=v
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("config",type=Path);p.add_argument("--require-config-sha256",required=True)
    a=p.parse_args()
    try:
        with a.config.open("rb") as f:raw=f.read(MAX_BYTES+1)
        if not 0<len(raw)<=MAX_BYTES or hashlib.sha256(raw).hexdigest()!=a.require_config_sha256:
            raise ValueError("approved config pin")
        r=review(json.loads(raw.decode("utf8"),object_pairs_hook=unique))
    except (ValueError,OSError,TypeError,UnicodeError,RecursionError):
        p.exit(2,"effective chat configuration evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
