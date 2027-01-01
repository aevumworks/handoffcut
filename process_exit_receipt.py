"""Distinguish independently observed child exit from a late wait result."""
import argparse
import json
from pathlib import Path

def review(expected_exit,wait_status,returned_exit,drain_required,drain_complete):
    if type(expected_exit) is not int or not 0<=expected_exit<=255:
        raise ValueError("independent normal child exit code required")
    if wait_status not in ('returned','timeout','error') or (returned_exit is not None and type(returned_exit) is not int):
        raise ValueError("explicit observed wait outcome required")
    if type(drain_required) is not bool or type(drain_complete) is not bool:
        raise ValueError("explicit output-drain evidence required")
    if wait_status!='returned':
        status='exit_observed_wait_incomplete'
    elif returned_exit!=expected_exit:
        status='exit_code_mismatch'
    elif drain_required and not drain_complete:
        status='exit_confirmed_output_incomplete'
    else:status='complete'
    return {'status':status,'matches':status=='complete','expected_exit':expected_exit,
            'returned_exit':returned_exit,'wait_status':wait_status,
            'drain_required':drain_required,'drain_complete':drain_complete}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('evidence',type=Path);a=p.parse_args()
    try:
        if a.evidence.stat().st_size>16_000:raise ValueError("evidence budget")
        v=json.loads(a.evidence.read_text(encoding='utf8'))
        if not isinstance(v,dict) or set(v)!={'expected_exit','wait_status','returned_exit','drain_required','drain_complete'}:raise ValueError("explicit five fields required")
        r=review(**v)
    except (ValueError,OSError) as e:p.error(str(e))
    print(json.dumps(r));return 0 if r['matches'] else 1

if __name__=='__main__':raise SystemExit(main())
