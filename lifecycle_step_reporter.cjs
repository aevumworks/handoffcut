const fs = require('node:fs');
class Recorder {
  constructor() {
    this.results = Object.create(null);
    this.started = new Map();
    this.finished = new Set();
    this.invalid = false;
  }
  onTestBegin(test, result) {
    if (result.retry !== 0 || Object.hasOwn(this.results, test.title)) {
      this.invalid = true;
      return;
    }
    this.results[test.title] = [];
  }
  onStepBegin(test, result, step) {
    if (step.category !== 'test.step') return;
    if (!Object.hasOwn(this.results, test.title) || this.finished.has(test.title)) {
      this.invalid = true;
      return;
    }
    const path = [step.title];
    for (let p = step.parent; p; p = p.parent)
      if (p.category === 'test.step') path.unshift(p.title);
    const row = {path, complete: false};
    this.results[test.title].push(row);
    this.started.set(step, row);
  }
  onStepEnd(test, result, step) {
    if (step.category !== 'test.step') return;
    const row = this.started.get(step);
    if (!row || step.error) this.invalid = true;
    if (row && !step.error) row.complete = true;
    this.started.delete(step);
  }
  onTestEnd(test, result) {
    if (!Object.hasOwn(this.results, test.title) || this.finished.has(test.title) || result.status !== 'passed')
      this.invalid = true;
    this.finished.add(test.title);
  }
  onEnd(result) {
    const total = Object.keys(this.results).length;
    if (this.invalid || result.status !== 'passed' || !total || this.started.size || this.finished.size !== total) {
      process.stderr.write('Lifecycle event ledger withheld: incomplete or unsuccessful run\n');
      return;
    }
    // Never overwrite an earlier run's ledger. Consumers must use a fresh
    // destination and check the matching approved test roster.
    fs.writeFileSync(process.env.LEDGER, JSON.stringify(this.results), {flag: 'wx'});
  }
}
module.exports = Recorder;
