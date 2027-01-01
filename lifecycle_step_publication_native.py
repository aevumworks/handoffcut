"""Verify that real local test outcomes gate publication of step evidence."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from lifecycle_step_receipt import completed_events,review
from lifecycle_step_native import study


def verify(module,output=None):
    module=Path(module).resolve();cli=module/'cli.js'
    base=study(module)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);ledger=root/'ledger.json';report=root/'report.json'
        (root/'reporter.cjs').write_text(Path(__file__).with_name('lifecycle_step_reporter.cjs').read_text())
        (root/'playwright.config.cjs').write_text('module.exports={testDir:".",workers:1,retries:0,reporter:[["json",{outputFile:'+json.dumps(str(report))+'}],["./reporter.cjs"]]};')
        prefix='const {test}=require('+json.dumps(str(module))+');\n'
        source=root/'steps.spec.cjs'
        cases=[('pass',"test('t',async()=>{await test.step('good',async()=>{});});",0,True),
               ('failed',"test('t',async()=>{await test.step('bad',async()=>{throw Error('fixture failure')});});",1,False),
               ('caught-step-failure',"test('t',async()=>{try{await test.step('bad',async()=>{throw Error('fixture failure')})}catch{};});",0,False),
               ('skipped',"test.skip('t',async()=>{});",0,False),
               ('duplicate-title',"test.describe('g1',()=>{test('t',async()=>{})});test.describe('g2',()=>{test('t',async()=>{})});",0,False)]
        results=[];files={}
        for name,body,code,published in cases:
            source.write_text(prefix+body)
            actual=root/f'{name}-ledger.json'
            proc=subprocess.run(['node',str(cli),'test','--config',str(root/'playwright.config.cjs')],cwd=root,env={**os.environ,'LEDGER':str(actual)},capture_output=True)
            assert proc.returncode==code,(name,proc.stdout,proc.stderr)
            assert actual.exists()==published,(name,proc.stdout,proc.stderr)
            if published:
                data=json.loads(actual.read_text()); assert review({'t':[['good']]},completed_events(data))['matched']
                files['pass-ledger.json']=actual.read_bytes();files['pass-report.json']=report.read_bytes()
                files['plan.json']=b'{"t":[["good"]]}\n'
            results.append(dict(case=name,exit_code=code,ledger_published=published))
        # Attempt to use the existing pass ledger as output for another
        # passing run; bytes must remain exactly what they were.
        source.write_text(prefix+cases[0][1].replace('good','changed'));old=root/'pass-ledger.json';before=old.read_bytes()
        proc=subprocess.run(['node',str(cli),'test','--config',str(root/'playwright.config.cjs')],cwd=root,env={**os.environ,'LEDGER':str(old)},capture_output=True)
        assert old.read_bytes()==before
        results.append(dict(case='existing-ledger',bytes_preserved=True))
        if output is not None:
            dest=Path(output);dest.mkdir(exist_ok=False)
            for name,content in files.items():
                with (dest/name).open('xb') as f:f.write(content)
    return dict(version=base['version'],normal_steps=base['events'],publication=results)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('module');p.add_argument('--output-dir');a=p.parse_args();print(json.dumps(verify(a.module,a.output_dir),sort_keys=True,separators=(',',':')))
