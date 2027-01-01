"""Publish a new Python source file only after parse-structure acceptance; never execute it."""
import argparse,ast,hashlib,json,os,tempfile
from pathlib import Path
from ast_source_receipt import read,review

def unparse_bytes(source):
    return (ast.unparse(ast.parse(source,type_comments=True))+"\n").encode("utf-8")

def publish(source,candidate,destination):
    result=review(source,candidate)
    if not result["matched"]:
        return {**result,"published":False}
    out=Path(destination)
    if out.exists() or out.is_symlink():raise FileExistsError("destination exists")
    fd,name=tempfile.mkstemp(prefix=".ast-source-",suffix=".py",dir=out.parent)
    stage=Path(name)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(candidate);f.flush();os.fsync(f.fileno())
        verified=read(stage)
        if verified!=candidate or not review(source,verified)["matched"]:
            raise ValueError("staged evidence differs")
        # Same-directory no-clobber publication, including a competing writer.
        os.link(stage,out)
        return {**result,"published":True}
    finally:stage.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("destination",type=Path)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--candidate",type=Path);g.add_argument("--unparse",action="store_true")
    p.add_argument("--require-source-sha256",required=True);a=p.parse_args()
    try:
        source=read(a.approved)
        if hashlib.sha256(source).hexdigest()!=a.require_source_sha256:raise ValueError("approved source digest")
        candidate=unparse_bytes(source) if a.unparse else read(a.candidate)
        result=publish(source,candidate,a.destination)
    except (OSError,ValueError,TypeError,SyntaxError,RecursionError,MemoryError):
        print(json.dumps({"status":"unavailable","published":False}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["published"])

if __name__=="__main__":raise SystemExit(main())
