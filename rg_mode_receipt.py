"""Compile one ripgrep mode and review an independently approved NUL path roster.

POSIX relative UTF-8 file names only. No filesystem search by the receipt.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

MAX_BYTES=2*1024*1024


def path_ok(text):
    return (isinstance(text,str) and text and not text.startswith('/')
            and '\x00' not in text and '\\' not in text
            and all(p not in ('','.','..') for p in text.split('/')))


def unique(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError('duplicate JSON key')
        out[key]=value
    return out


def plan(raw,pin):
    if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError('approved plan pin or size mismatch')
    x=json.loads(raw.decode('utf8'),object_pairs_hook=unique)
    if not isinstance(x,dict) or x.get('mode') not in ('inventory','literal-match'):
        raise ValueError('explicit search mode required')
    keys={'mode','expected_paths'} | ({'literal'} if x['mode']=='literal-match' else set())
    if set(x)!=keys or not isinstance(x['expected_paths'],list) or len(x['expected_paths'])>10000:
        raise ValueError('invalid approved roster')
    if any(not path_ok(p) for p in x['expected_paths']) or len(set(x['expected_paths']))!=len(x['expected_paths']):
        raise ValueError('ambiguous approved paths')
    if x['mode']=='literal-match' and (not isinstance(x['literal'],str) or not x['literal'] or any(c in x['literal'] for c in '\r\n\x00') or len(x['literal'])>4096):
        raise ValueError('single-line literal required')
    for path in x['expected_paths']:path.encode('utf8')
    if 'literal' in x:x['literal'].encode('utf8')
    return x


def compile_args(x):
    # One mutually exclusive mode selector. No caller flags, regex or shell.
    base=['--no-config','--null','--no-ignore','--hidden']
    if x['mode']=='inventory':
        return base+['--files','--','.']
    if x['mode']=='literal-match':
        return base+['--files-with-matches','--fixed-strings','--',x['literal'],'.']
    raise ValueError('unknown mode')


def review(x,raw,status):
    if type(status) is not int or status not in (0,1) or len(raw)>MAX_BYTES:
        raise ValueError('incomplete or unavailable native result')
    if raw and not raw.endswith(b'\0'):
        raise ValueError('NUL-delimited paths required')
    parts=raw.split(b'\0')[:-1] if raw else []
    paths=[]
    for part in parts:
        p=part.decode('utf8')
        if p.startswith('./'):p=p[2:]
        if not path_ok(p):raise ValueError('unexpected path shape')
        paths.append(p)
    expected=Counter(x['expected_paths'])
    actual=Counter(paths)
    # rg exits 1 for no matches, including an empty inventory.
    expected_status=0 if expected else 1
    return dict(matched=expected==actual and status==expected_status,
                expected=len(expected),observed=len(paths),
                missing=sum((expected-actual).values()),extra=sum((actual-expected).values()),
                duplicate_count=len(paths)-len(actual),expected_status=expected_status,observed_status=status,
                stdout_sha256=hashlib.sha256(raw).hexdigest())


def bounded(path):
    with path.open('rb') as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('input budget')
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan',type=Path);p.add_argument('--require-plan-sha256',required=True)
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('args')
    r=sub.add_parser('review');r.add_argument('stdout',type=Path);r.add_argument('--status',type=int,required=True)
    a=p.parse_args()
    try:
        approved=plan(bounded(a.plan),a.require_plan_sha256)
        if a.action=='args':
            print(json.dumps(compile_args(approved),ensure_ascii=False));return 0
        result=review(approved,bounded(a.stdout),a.status)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError):
        p.exit(2,'native path roster unavailable\n')
    print(json.dumps(result,sort_keys=True));return int(not result['matched'])
if __name__=='__main__':raise SystemExit(main())
