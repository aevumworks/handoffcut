"""Exact ordered identity and null preservation for keyed tool result rows."""
import argparse
import hashlib
import json
from pathlib import Path


def validate(rows):
    if type(rows) is not list or not 1<=len(rows)<=100_000:raise ValueError('bounded nonempty row roster required')
    ids=set()
    for r in rows:
        if type(r) is not dict or set(r)!={'id','value'} or type(r['id']) is not str or not r['id'] or r['id'] in ids or (r['value'] is not None and type(r['value']) is not str):raise ValueError('unique literal row ID and nullable string required')
        ids.add(r['id'])
    return rows


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key')
        d[k]=v
    return d


def model_rows(blocks):
    if type(blocks) is not list or any(type(b) is not str for b in blocks):raise ValueError('expected literal text block roster')
    rows=[json.loads(b,object_pairs_hook=unique) for b in blocks]
    return validate(rows)


def review(approved,actual):
    expected=validate(approved)
    if type(actual) is not dict or set(actual)!={'content','structured'} or type(actual['structured']) is not dict or set(actual['structured'])!={'result'}:
        raise ValueError('expected content and structured result')
    if type(actual['content']) is not list or any(type(b) is not str for b in actual['content']):raise ValueError('expected text block array')
    structured=validate(actual['structured']['result'])
    try:legacy=model_rows(actual['content']);legacy_ok=legacy==expected
    except (ValueError,TypeError):legacy_ok=False
    return dict(expected_count=len(expected),content_count=len(actual['content']),structured_count=len(structured),structured_matches=structured==expected,content_matches=legacy_ok,matched=legacy_ok and structured==expected)


def read(path,pin=None):
    with Path(path).open('rb') as f:data=f.read(16*1024*1024+1)
    if len(data)>16*1024*1024 or (pin is not None and hashlib.sha256(data).hexdigest()!=pin):raise ValueError('plan pin or byte budget')
    return json.loads(data,object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved');p.add_argument('actual');p.add_argument('--approved-sha256',required=True);a=p.parse_args()
    try:r=review(read(a.approved,a.approved_sha256),read(a.actual))
    except (ValueError,TypeError,OSError):p.exit(2,'tool row evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matched'])
if __name__=='__main__':raise SystemExit(main())
