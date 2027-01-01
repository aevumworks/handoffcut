"""Local synthetic child processes; kernel waitid observes exit without reaping."""
import json
import os
import subprocess
import sys
from process_exit_receipt import review

def replay():
    rows=[]
    for code in [0,7]:
     for pipes in [False,True]:
      for op,timeout in [('wait',-1),('wait',0),('communicate',0),('communicate',1)]:
        for rep in range(2):
            # Child writes only these explicit invented markers when pipes exist.
            script="import sys;"+("sys.stdout.write('demo-out');sys.stderr.write('demo-err');" if pipes else "")+f"sys.exit({code})"
            p=subprocess.Popen([sys.executable,'-c',script],stdout=subprocess.PIPE if pipes else subprocess.DEVNULL,stderr=subprocess.PIPE if pipes else subprocess.DEVNULL)
            try:
                kernel=os.waitid(os.P_PID,p.pid,os.WEXITED|os.WNOWAIT)
                assert kernel.si_code==os.CLD_EXITED and kernel.si_status==code
                returned=None;drain=False
                try:
                    if op=='wait':returned=p.wait(timeout=timeout)
                    else:
                        out,err=p.communicate(timeout=timeout);returned=p.returncode
                        drain=(out==b'demo-out' and err==b'demo-err') if pipes else True
                    state='returned'
                except subprocess.TimeoutExpired:state='timeout'
                report=review(code,state,returned,pipes and op=='communicate',drain)
                # Establish eventual outputs independently, without calling a new child.
                out,err=p.communicate(timeout=5)
                assert p.returncode==code
                if pipes:
                    assert out==b'demo-out' and err==b'demo-err'
                rows.append({'exit':code,'pipes':pipes,'operation':op,'timeout':timeout,'rep':rep,'receipt':report,'eventual_output_verified':pipes})
            finally:
                if p.poll() is None:p.kill();p.communicate()
    return {'python':sys.version.split()[0],'rows':rows}

if __name__=='__main__':print(json.dumps(replay(),indent=2))
