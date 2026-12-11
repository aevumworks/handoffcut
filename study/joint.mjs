// Independent enumeration of outputs for three possible observations.
import {ceiling} from "../core.mjs";

const layouts = [
  ["aabb", "0102"], // one cross-trial overlap
  ["aabb", "0012"], // possible failure within a trial
  ["aabb", "0101"], // two overlaps
  ["abcd", "0000"], // higher-order conflict
  ["abcc", "0010"], // trial weights matter
];
let checked = 0, strictlyTighter = 0;
for (const [trials, obs] of layouts) {
  for (let code=0; code<7**4; code++) {
    const cases = [...trials].map((trial,i) => ({
      id:String(i), trial, handoff:obs[i], facts:{},
      allow:[..."ABC"].filter((_,j) => (1+Math.floor(code/7**i)%7) & (1<<j))
    }));
    const score = answers => {
      const failed = cases.filter(r => !r.allow.includes(answers[r.handoff]));
      return new Set(trials).size - new Set(failed.map(r => r.trial)).size;
    };
    let brute = 0;
    for (const x of "ABC") for (const y of "ABC") for (const z of "ABC") {
      brute = Math.max(brute, score([x,y,z]));
    }
    const result = ceiling({costs:{},cases});
    const lookup = Object.fromEntries(result.policy.map(r => [r.handoff,r.action]));
    if (result.optimum !== brute || score(lookup) !== brute) throw Error(JSON.stringify(cases));
    if (result.optimum < result.localBound) strictlyTighter++;
    checked++;
  }
}
console.log(JSON.stringify({checked,strictlyTighter}));
