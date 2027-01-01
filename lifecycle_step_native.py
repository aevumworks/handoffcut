"""Actual Playwright test runner, no browser or external service."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from lifecycle_step_receipt import observed,review,completed_events

REPORTER=Path(__file__).with_name('lifecycle_step_reporter.cjs').read_text()


def study(module):
    module=Path(module).resolve();cli=module/'cli.js';version=json.loads((module/'package.json').read_text())['version']
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);report=root/'report.json';ledger=root/'ledger.json'
        (root/'reporter.cjs').write_text(REPORTER)
        source='''const {test: base}=require(MODULE);
const test=base.extend({resource: async ({},use)=>{
 await base.step('fixture setup',async()=>{});await use(42);await base.step('fixture cleanup',async()=>{});
}});
test.beforeEach(async()=>{await test.step('before',async()=>{});});
test.afterEach(async()=>{await test.step('after',async()=>{});});
test('with fixture',async({resource})=>{await test.step('body',async()=>{await test.step('nested',async()=>{});});});
test('without fixture',async()=>{await test.step('body',async()=>{});});
'''.replace('MODULE',json.dumps(str(module)))
        (root/'steps.spec.cjs').write_text(source)
        config='module.exports={testDir:".",workers:1,retries:0,reporter:[["json",{outputFile:'+json.dumps(str(report))+'}],["./reporter.cjs"]]};'
        (root/'playwright.config.cjs').write_text(config)
        run=subprocess.run(['node',str(cli),'test','--config',str(root/'playwright.config.cjs')],cwd=root,env={**os.environ,'LEDGER':str(ledger)},capture_output=True)
        assert run.returncode==0,(run.stdout,run.stderr)
        event=completed_events(json.loads(ledger.read_text()))
        native=observed(json.loads(report.read_text()))
        plan={'with fixture':[['before'],['fixture setup'],['body'],['body','nested'],['after'],['fixture cleanup']], 'without fixture':[['before'],['body'],['after']]}
        # Expected lifecycle order is independent of serialized report.
        assert review(plan,event)['matched'],event
        return dict(version=version,plan=plan,events=event,serialized=native,comparison=review(plan,native))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('module');a=p.parse_args();print(json.dumps(study(a.module),sort_keys=True,separators=(',',':')))
