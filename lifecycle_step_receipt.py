"""Validate ordered user-step evidence in a bounded ordinary Playwright JSON report."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def observed(report):
    result={}
    def tree(steps,prefix=()):
        for step in steps:
            path=prefix+(step['title'],)
            yield list(path)
            yield from tree(step.get('steps',[]),path)
    def suites(items):
        for suite in items:
            for spec in suite.get('specs',[]):
                for test in spec['tests']:
                    key=spec['title']
                    if key in result or len(test['results'])!=1:raise ValueError('ambiguous test identity or retry')
                    run=test['results'][0]
                    if run['status']!='passed':raise ValueError('test outcome unavailable')
                    result[key]=list(tree(run.get('steps',[])))
            suites(suite.get('suites',[]))
    suites(report['suites']);return result


def completed_events(data):
    if type(data) is not dict:raise ValueError('expected event ledger')
    result={}
    for key,rows in data.items():
        if type(rows) is not list or any(type(r) is not dict or set(r)!={'path','complete'} or r['complete'] is not True for r in rows):
            raise ValueError('incomplete user step events')
        result[key]=[r['path'] for r in rows]
    return result


def review(plan,actual):
    if type(plan) is not dict or not plan or type(actual) is not dict or set(plan)!=set(actual):
        raise ValueError('complete unique test roster required')
    rows=[]
    for key,expected in plan.items():
        paths=actual[key]
        if type(expected) is not list or type(paths) is not list or any(type(p) is not list or not p or any(type(v) is not str or not v for v in p) for p in expected+paths):
            raise ValueError('invalid path roster')
        missing=Counter(map(tuple,expected))-Counter(map(tuple,paths))
        extra=Counter(map(tuple,paths))-Counter(map(tuple,expected))
        rows.append(dict(test=key,expected=len(expected),observed=len(paths),matched=expected==paths,missing=[list(p) for p in missing.elements()],extra=[list(p) for p in extra.elements()],order_only=not missing and not extra and expected!=paths))
    return dict(matched=all(r['matched'] for r in rows),rows=rows)


def read(path,pin=None):
    with Path(path).open('rb') as f:data=f.read(16*1024*1024+1)
    if len(data)>16*1024*1024 or (pin is not None and hashlib.sha256(data).hexdigest()!=pin):raise ValueError('byte budget or pin')
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError("duplicate JSON key")
            result[key]=value
        return result
    return json.loads(data,object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('report');p.add_argument('--plan-sha256',required=True);p.add_argument('--events',action='store_true');a=p.parse_args()
    try:r=review(read(a.plan,a.plan_sha256),(completed_events if a.events else observed)(read(a.report)))
    except (KeyError,TypeError,ValueError,OSError,RecursionError):p.exit(2,'test step evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matched'])
if __name__=='__main__':raise SystemExit(main())
