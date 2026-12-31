"""Publish completed validated PCM to a new local file, never overwrite one."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import wave
from speech_publication_receipt import review,digest,MAX

def publish(events,destination,pcm_sha256,frames):
    if not digest(pcm_sha256) or type(frames) is not int or not 1<=frames<=(MAX-44)//2:
        raise ValueError("approved PCM contract")
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():raise FileExistsError("choose a new destination")
    # Same-directory staging keeps the final no-clobber hardlink on one filesystem.
    fd,name=tempfile.mkstemp(prefix=".speech-stage-",suffix=".wav",dir=destination.parent)
    stage=Path(name)
    try:
        count=0;last=None;hasher=hashlib.sha256()
        with os.fdopen(fd,"w+b") as raw:
            with wave.open(raw,"wb") as w:
                w.setparams((1,2,24000,0,"NONE","not compressed"))
                for number,item in enumerate(events):
                    if number>=100000 or not isinstance(item,tuple) or len(item)!=2 or last is not None:
                        raise ValueError("event roster or trailing event")
                    kind,value=item
                    if kind=="done":
                        if value!="completed":raise ValueError("speech not completed")
                        last=value;continue
                    if kind!="pcm" or not isinstance(value,bytes) or count+len(value)>frames*2:
                        raise ValueError("PCM event extent")
                    count+=len(value);hasher.update(value);w.writeframesraw(value)
                if last!="completed" or count!=frames*2 or hasher.hexdigest()!=pcm_sha256:
                    raise ValueError("terminal status, length or digest")
            raw.flush();os.fsync(raw.fileno())
        plan={"status":"completed","previous_sha256":"0"*64,"pcm_sha256":pcm_sha256,"frames":frames}
        with stage.open("rb") as f:artifact=f.read(MAX+1)
        if not review(plan,artifact)["match"]:raise ValueError("staged PCM mismatch")
        os.link(stage,destination)  # no-clobber, fails if another file already exists
        return {"published":True,"frames":frames,"wav_sha256":hashlib.sha256(artifact).hexdigest()}
    finally:
        # This path was created by mkstemp, never the destination.
        stage.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("events",type=Path);p.add_argument("destination",type=Path)
    p.add_argument("--require-events-sha256",required=True);p.add_argument("--pcm-sha256",required=True);p.add_argument("--frames",type=int,required=True);a=p.parse_args()
    try:
        with a.events.open("rb") as f:raw=f.read(8*1024*1024+1)
        if len(raw)>8*1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_events_sha256:raise ValueError("events pin")
        rows=json.loads(raw)
        if not isinstance(rows,list) or len(rows)>100000:raise ValueError("events")
        def events():
            for row in rows:
                if not isinstance(row,list) or len(row)!=2:raise ValueError("event")
                kind,value=row
                yield (kind,bytes.fromhex(value) if kind=="pcm" else value)
        r=publish(events(),a.destination,a.pcm_sha256,a.frames)
    except (OSError,ValueError,TypeError):p.exit(2,"speech stage not published\n")
    print(json.dumps(r,sort_keys=True));return 0
if __name__=="__main__":raise SystemExit(main())
