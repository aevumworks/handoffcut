// Native replay checks must execute, not merely skip successfully.
import {spawnSync} from 'node:child_process';

const files=['test/queue-observation.test.mjs','test/queue-join-receipt.test.mjs',
  'test/thread-cancel-receipt.test.mjs','test/receiver-read-snapshot.test.mjs',
  'test/receiver-generation-fence.test.mjs'];
const run=spawnSync(process.execPath,['--test','--test-reporter=tap',...files],
  {cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000});
if(run.stdout)process.stdout.write(run.stdout);
if(run.stderr)process.stderr.write(run.stderr);
const counts=Object.fromEntries([...String(run.stdout??'').matchAll(/^# (tests|pass|fail|cancelled|skipped|todo) ([0-9]+)\r?$/gm)]
  .map(match=>[match[1],Number(match[2])]));
if(run.error || run.status!==0 || counts.tests!==6 || counts.pass!==6 ||
   ['fail','cancelled','skipped','todo'].some(key=>counts[key]!==0)){
  console.error('REQUIRED_QUEUE_TESTS: expected six executed tests, no skips');
  process.exitCode=1;
}
