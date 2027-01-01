"""Compare real search frontends on a small, entirely synthetic repository."""
import json,subprocess,tempfile
from pathlib import Path
from search_scope_receipt import review

FILES=['app.ts','app.tsx','README.md','src/a.ts','src/b.tsx','src/note.md','src/ui/c.tsx','src/ui/deep/d.ts','docs/readme.md','docs/中文 文件.ts','test/a.ts','assets/a.txt']
PATTERNS=['*.ts','*.tsx','*.{ts,tsx}','**/*.ts','src/**','src/**/*.ts','src/*.ts','docs/**','*.md','docs/*.ts','test/*.ts','assets/*.txt']

def run():
    rows=[]
    with tempfile.TemporaryDirectory(prefix='scope fixture ') as tmp:
        root=Path(tmp)
        for name in FILES:
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('needle\n',encoding='utf-8')
        def call(cmd):
            r=subprocess.run(cmd,cwd=root,capture_output=True,timeout=15)
            if r.returncode not in (0,1):raise ValueError('native search command failed')
            return sorted(x.removeprefix('./') for x in r.stdout.decode().splitlines())
        for pattern in PATTERNS:
            for route,argv in [('rg',['rg','-l','-F','--glob',pattern,'needle','.']),('grep',['grep','-rlF','--include='+pattern,'needle','.'])]:
                observed=call(argv);rows.append(dict(pattern=pattern,route=route,observed=observed,**review(FILES,pattern,observed)))
        subprocess.run(['git','init','-q'],cwd=root,check=True);subprocess.run(['git','add','--',*FILES],cwd=root,check=True)
        for pattern in PATTERNS:
            observed=call(['git','-c','core.quotePath=false','grep','-l','-F','needle','--',pattern]);rows.append(dict(pattern=pattern,route='git',observed=observed,**review(FILES,pattern,observed)))
    return {'versions':{c:subprocess.check_output([c,'--version'],text=True).splitlines()[0] for c in ('rg','git','grep')},'paths':FILES,'rows':rows}

if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=2))
