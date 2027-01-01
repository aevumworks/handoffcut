"""Read-only search coverage receipt over an explicit path roster, not a filesystem crawl."""
import argparse
import hashlib
import json
from pathlib import Path
import fnmatch
import functools
import re

MAX_PATHS=100_000


def valid_path(path):
    return (type(path) is str and 0<len(path)<=512 and '\\' not in path and not any(c in path for c in '\0\r\n')
            and all(p not in ('','.','..') for p in path.split('/')) and not path.startswith('/'))


def patterns(pattern):
    if type(pattern) is not str or not 1<=len(pattern)<=256 or '\\' in pattern or '\0' in pattern or pattern.startswith('/') or any(p in ('','.','..') for p in pattern.split('/')):
        raise ValueError('relative POSIX glob required')
    # A deliberately narrow one-level alternative of literal suffixes.
    if '{' in pattern or '}' in pattern:
        m=re.fullmatch(r'([^{}]*)\{([A-Za-z0-9_,.-]+)\}([^{}]*)',pattern)
        if not m:raise ValueError('unsupported alternatives')
        alts=m.group(2).split(',')
        if not 2<=len(alts)<=16 or any(not a for a in alts):raise ValueError('bounded alternatives required')
        values=[m.group(1)+a+m.group(3) for a in alts]
    else:values=[pattern]
    for value in values:
        if any(p in ('','.','..') for p in value.split('/')) or any(c in value for c in '[]!') or any('**' in p and p!='**' for p in value.split('/')):
            raise ValueError('only *, ?, whole-segment ** and literal alternatives supported')
    return values


def matches(path,pattern):
    parts=path.split('/')
    if '/' not in pattern:return fnmatch.fnmatchcase(parts[-1],pattern)
    terms=pattern.split('/')
    @functools.lru_cache(None)
    def step(i,j):
        if j==len(terms):return i==len(parts)
        if terms[j]=='**':
            if j==len(terms)-1:return i<len(parts)
            return step(i,j+1) or (i<len(parts) and step(i+1,j))
        return i<len(parts) and fnmatch.fnmatchcase(parts[i],terms[j]) and step(i+1,j+1)
    return step(0,0)


def select(paths,pattern):
    if type(paths) is not list or len(paths)>MAX_PATHS or any(not valid_path(p) or len(p.split('/'))>64 for p in paths) or len(set(paths))!=len(paths):
        raise ValueError('explicit unique bounded relative path roster required')
    expanded=patterns(pattern)
    return sorted(p for p in paths if any(matches(p,g) for g in expanded))


def review(paths,pattern,observed):
    expected=select(paths,pattern)
    if type(observed) is not list or len(observed)>MAX_PATHS or any(not valid_path(p) for p in observed) or len(set(observed))!=len(observed):raise ValueError('explicit unique observed paths required')
    missing=sorted(set(expected)-set(observed));extra=sorted(set(observed)-set(expected))
    return {'accepted':not missing and not extra,'expected_count':len(expected),'observed_count':len(observed),'missing':missing,'extra':extra}


def bounded(path):
    with Path(path).open('rb') as stream:raw=stream.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:raise ValueError('file byte budget')
    return raw


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate member')
        out[k]=v
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('observed');p.add_argument('--require-plan-sha256',required=True);a=p.parse_args()
    try:
        raw=bounded(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError('plan digest mismatch')
        plan=json.loads(raw,object_pairs_hook=unique)
        if type(plan) is not dict or set(plan)!={'matching_paths','include_pattern'}:raise ValueError('explicit known matches and glob required')
        result=review(plan['matching_paths'],plan['include_pattern'],json.loads(bounded(a.observed),object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,RecursionError):
        print(json.dumps({'status':'unavailable'}));return 2
    print(json.dumps(result,sort_keys=True));return 0 if result['accepted'] else 1

if __name__=='__main__':raise SystemExit(main())
