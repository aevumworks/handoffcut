"""Pack and install the local source in a temporary offline npm workspace."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]


def run():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        env={**os.environ,"npm_config_cache":str(root/"cache")}
        def npm(*args):
            subprocess.run(["npm",*args],cwd=ROOT,env=env,check=True,capture_output=True,timeout=60)
        npm("pack","--ignore-scripts","--pack-destination",str(root))
        archive,=root.glob("handoffcut-*.tgz")
        install=root/"installed"
        npm("install","--offline","--ignore-scripts","--no-audit","--no-fund",
            "--prefix",str(install),str(archive))
        cli=install/"node_modules"/"handoffcut"/"cli.mjs"
        approved={"authority":"receiver","operation":"job","target":"inbox","payloadSha256":"a"*64}
        contract=root/"approved.json"
        contract.write_text(json.dumps(approved),encoding="utf8")
        row={**approved,"effectId":"1"}
        pin=hashlib.sha256(contract.read_bytes()).hexdigest()
        for name,rows,complete,status,exact in [
            ("match",[row],True,0,"yes"),
            ("wrong",[{**row,"target":"other"}],True,1,"no"),
            ("unknown",[row],False,1,"unknown")]:
            data=json.dumps({"operation":"job","complete":complete,"effects":rows})
            command=["delivery-gate",str(contract),"-","--require-contract-sha256",pin]
            outputs=[]
            for script in (ROOT/"cli.mjs",cli):
                result=subprocess.run(["node",str(script),*command],cwd=root,input=data,
                                      text=True,capture_output=True,timeout=15)
                assert result.returncode==status,result.stderr
                assert json.loads(result.stdout)["exactlyOnce"]==exact
                outputs.append(result.stdout)
            assert outputs[0]==outputs[1],name
            print(name,status,exact)
        print("Six actual source/installed calls agree; local npm pack/install only")
        combined=root/"combined.json";observation=root/"stream.json"
        combined.write_text(json.dumps({"stream":{"operation":"job","requestSha256":"b"*64,"expectedChoices":1},
                                       "receiver":approved}),encoding="utf8")
        pin=hashlib.sha256(combined.read_bytes()).hexdigest()
        stream={"operation":"job","requestSha256":"b"*64,"lifecycle":"iteration_returned",
                "events":[{"index":0,"finish_reason":"stop"}]}
        for name,obs,rows,complete,status,exact in [
            ("exact",stream,[row],True,0,"yes"),
            ("interrupted",{**stream,"lifecycle":"iteration_failed"},[row],True,1,"yes"),
            ("missing_finish",{**stream,"events":[]},[row],True,1,"yes"),
            ("wrong_binding",{**stream,"requestSha256":"c"*64},[row],True,1,"yes"),
            ("missing_effect",stream,[],True,1,"no"),
            ("incomplete",stream,[row],False,1,"unknown")]:
            observation.write_text(json.dumps(obs),encoding="utf8")
            data=json.dumps({"operation":"job","complete":complete,"effects":rows})
            command=["stream-settlement-gate",str(combined),str(observation),"-","--require-contract-sha256",pin]
            outputs=[]
            for script in (ROOT/"cli.mjs",cli):
                result=subprocess.run(["node",str(script),*command],cwd=root,input=data,
                                      text=True,capture_output=True,timeout=15)
                assert result.returncode==status,result.stderr
                parsed=json.loads(result.stdout)
                assert parsed["matched"]==(status==0) and parsed["receiver"]["exactlyOnce"]==exact
                outputs.append(result.stdout)
            assert outputs[0]==outputs[1],name
        print("12 actual source/installed stream gate invocations agree")


if __name__=="__main__":run()
