import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>spawnSync(bin,
  ['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,10))'],{cwd}).status===0);
test('actual loopback HTTP timeouts do not establish receiver settlement',{
  skip:python?false:'requires Python 3.10+ and SQLite'
},()=>{
  const p=spawnSync(python,['-B','examples/http-timeout-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(p.status,0,p.stderr);
  const rows=JSON.parse(p.stdout);
  assert.deepEqual(Object.values(rows).map(r=>r.client_error),Array(3).fill('TimeoutError'));
  const unknown={exactlyOnce:'unknown',atLeastOnce:'unknown'};
  const yes={exactlyOnce:'yes',atLeastOnce:'yes'};
  const no={exactlyOnce:'no',atLeastOnce:'no'};
  assert.deepEqual(rows.never_committed.at_timeout.receipt,unknown);
  assert.deepEqual(rows.committed_after_timeout.at_timeout.receipt,unknown);
  assert.deepEqual(rows.never_committed.after_settlement.receipt,no);
  assert.deepEqual(rows.committed_after_timeout.after_settlement.receipt,yes);
  assert.deepEqual(rows.committed_before_timeout.at_timeout.receipt,{exactlyOnce:'unknown',atLeastOnce:'yes'});
  assert.deepEqual(rows.committed_before_timeout.after_settlement.receipt,yes);
  assert.deepEqual(Object.values(rows).map(r=>r.at_timeout.committed_rows),[1,0,0]);
  assert.deepEqual(Object.values(rows).map(r=>r.after_settlement.committed_rows),[1,0,1]);
});

test('only expected closed-socket reply failures are tolerated',{
  skip:python?false:'requires Python 3.10+ and SQLite'
},()=>{
  const source=String.raw`
import runpy, sqlite3
reply=runpy.run_path("examples/http-timeout-receipt.py")["reply_to_closed_client"]
class Handler:
    def __init__(self, stage, error):
        self.stage,self.error=stage,error
        self.wfile=self
    def call(self,stage):
        if stage==self.stage: raise self.error
    def send_response(self,*a): self.call("response")
    def send_header(self,*a): self.call("header")
    def end_headers(self): self.call("end")
    def write(self,*a): self.call("write")
reply(Handler("none",None))
for stage in ("response","header","end","write"):
    for err in (BrokenPipeError(32,"pipe"),ConnectionResetError(104,"reset"),
                ConnectionAbortedError(10053,"abort")):
        reply(Handler(stage,err))
    for err in (OSError(5,"I/O failure"),ValueError("invalid"),
                sqlite3.OperationalError("database error")):
        try: reply(Handler(stage,err))
        except type(err) as got:
            assert got is err
        else: raise AssertionError("unexpected error was swallowed")
print("12 disconnections tolerated; 12 unexpected failures propagated")
`;
  const p=spawnSync(python,['-B','-c',source],{cwd,encoding:'utf8',timeout:10000});
  assert.equal(p.status,0,p.stderr);
  assert.match(p.stdout,/12 disconnections tolerated; 12 unexpected failures propagated/);
});
