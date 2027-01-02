"""Read-only syntax and lookup preflight of a pinned UTF-8 INI file."""
import argparse,configparser,hashlib,json
from pathlib import Path
import sys
from interpolation_scan import scan
LIMIT=1024*1024

def review(raw,mode):
    if len(raw)>LIMIT or mode not in ("basic","extended"):raise ValueError("input size or mode")
    resolver=configparser.BasicInterpolation() if mode=="basic" else configparser.ExtendedInterpolation()
    parser=configparser.ConfigParser(interpolation=resolver)
    parser.read_string(raw.decode("utf-8-sig"))
    rows=[]
    sections=[parser.default_section]+parser.sections()
    for section in sections:
        options=sorted(parser[section])
        for option in options:
            if len(rows)>=4096:raise ValueError("effective option budget")
            value=parser.get(section,option,raw=True)
            position=scan(value,mode)
            if position is not None:
                status={"kind":"syntax","position":position}
            else:
                try:
                    parser.get(section,option)
                    status={"kind":"ok"}
                except configparser.InterpolationError as exc:
                    status={"kind":"lookup","error":type(exc).__name__}
            rows.append({"section":section,"option":option,**status})
    return {"matched":all(r["kind"]=="ok" for r in rows),"options":rows}
def main(args=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("ini",type=Path);p.add_argument("--mode",choices=("basic","extended"),required=True);p.add_argument("--source-sha256",required=True);a=p.parse_args(args)
    try:
        with a.ini.open("rb") as f:raw=f.read(LIMIT+1)
        if hashlib.sha256(raw).hexdigest()!=a.source_sha256:raise ValueError("source digest")
        report=review(raw,a.mode);print(json.dumps(report));return int(not report["matched"])
    except (ValueError,OSError,configparser.Error,RecursionError,TypeError) as exc:
        # Do not print raw configuration values or exception messages.
        print(json.dumps({"unavailable":type(exc).__name__}));return 2
if __name__=="__main__":sys.exit(main())
