import json
import os
from pathlib import Path
import subprocess
import tempfile

ENV={**{k:v for k,v in os.environ.items() if not k.startswith("GIT_")}, "GIT_CONFIG_NOSYSTEM":"1", "GIT_CONFIG_GLOBAL":os.devnull,
     "GIT_AUTHOR_NAME":"Fixture", "GIT_AUTHOR_EMAIL":"fixture@example.invalid",
     "GIT_COMMITTER_NAME":"Fixture", "GIT_COMMITTER_EMAIL":"fixture@example.invalid",
     "GIT_AUTHOR_DATE":"2000-01-01T12:00:00Z", "GIT_COMMITTER_DATE":"2000-01-01T12:00:00Z",
     "LC_ALL":"C"}
def git(repo,*args,data=None):
    return subprocess.run(["git","-C",str(repo),*args],input=data,env=ENV,
                          text=True,capture_output=True,check=True).stdout.strip()
REF="refs/heads/main"
PAYLOAD="fictional release artifact v2\n"

def run(base,name,writes,keep=True):
    repo=base/name
    repo.mkdir()
    git(repo,"init","--bare","--initial-branch=main","--object-format=sha1")
    hooks=repo/"hooks"
    git(repo,"config","core.hooksPath",str(hooks))
    git(repo,"config","core.logAllRefUpdates","true" if keep else "false")
    hook=hooks/"reference-transaction"
    hook.write_text('#!/bin/sh\nif [ "$1" = "committed" ]; then cat >> committed.log; fi\n')
    hook.chmod(0o755)
    blob=git(repo,"hash-object","-w","--stdin",data=PAYLOAD)
    tree=git(repo,"mktree",data=f"100644 blob {blob}\tartifact.txt\n")
    scratch=git(repo,"commit-tree",tree,data="delivered scratch revision\n")
    final=git(repo,"commit-tree",tree,data="delivered final revision\n")
    sequence={"scratch":scratch,"final":final}
    for step in writes:
        git(repo,"update-ref",REF,sequence[step])
    committed=[line.split()[1] for line in (repo/"committed.log").read_text().splitlines()
               if line.split()[2]==REF]
    assert committed==[sequence[step] for step in writes],committed
    local=git(repo,"reflog","show","--format=%H",REF).splitlines()
    snapshot=(git(repo,"rev-parse",REF),git(repo,"rev-parse",REF+":artifact.txt"))
    assert snapshot==(final,blob)
    # Compare all stored object identifiers, not only the latest ref and reachable graph.
    stored=sorted(git(repo,"cat-file","--batch-all-objects","--batch-check=%(objectname)").splitlines())
    reachable=git(repo,"rev-list","--objects",REF)
    clone=base/(name+"-client")
    git(base,"clone","--no-local","--quiet",str(repo),str(clone))
    clone_history=git(clone,"reflog","show","--format=%H",REF).splitlines()
    assert clone_history==[final],clone_history
    observation=[{"ref":snapshot[0],"blob":snapshot[1]}]*2
    return {"observed":observation,"stored":stored,"reachable":reachable,
            "committed":committed,"reflog":local}

def verdict(ids,complete):
    data={"complete":complete,"effects":[
        {"authority":"fixture-local-ref", "effectId":oid, "matches":True} for oid in ids]}
    cli=(Path(__file__).resolve().parents[2]/"cli.mjs")
    result=subprocess.run(["node",str(cli),"receipt-summary","-"],
                          input=json.dumps(data),text=True,capture_output=True,check=True)
    return json.loads(result.stdout)["exactlyOnce"]

with tempfile.TemporaryDirectory() as folder:
    base=Path(folder)
    a=run(base,"A",["final"])
    b=run(base,"B",["scratch","final"])
    c=run(base,"C",["scratch","final"],False)
    for key in ("observed","stored","reachable"):
        assert a[key]==b[key]==c[key],key
    assert len(a["reflog"])==1 and len(b["reflog"])==2 and not c["reflog"]
    full=[verdict(x["reflog"],True) for x in (a,b)]
    latest=[verdict([obs["ref"] for obs in x["observed"]],False) for x in (a,b,c)]
    assert full==["yes","no"] and latest==["unknown"]*3
    print(json.dumps({
        "latest_observation_equal":True,"object_inventory_equal":True,"reachable_graph_equal":True,
        "actual_ref_transitions":[len(x["committed"]) for x in (a,b,c)],
        "retained_reflog_records":[len(x["reflog"]) for x in (a,b,c)],
        "closed_reflog_verdicts":full,
        "latest_only_verdicts":latest,
        "ordinary_clone_did_not_import_historical_transitions":True,
        "no_reflog_without_other_evidence":verdict([],False),
        "scope":"One controlled Git ref; each update of the ref to the version's artifact is an effect. Not a push count.",
    },sort_keys=True,indent=2))
