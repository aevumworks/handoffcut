import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { ceiling, compile } from "../core.mjs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const strict = JSON.parse(read("../examples/receipt-once.json"));
const weak = JSON.parse(read("../examples/receipt-at-least.json"));

test("counting log rows cannot separate replay from a second effect", () => {
  const countOnly = {
    costs: { rows: 1 },
    cases: strict.cases.filter(r => ["B", "C"].includes(r.id)).map(r => ({
      ...r, facts: { rows: String(r.facts.history.split(", ").length) }
    }))
  };
  assert.equal(ceiling(countOnly, ["rows"]).optimum, 1);
  assert.equal(compile(countOnly).impossible.length, 2);
});

test("receipt deep link, answer controls, contract switch and custom import", async () => {
  const script = read("../docs/index.html").match(/<script type="module">([\s\S]*?)<\/script>/)[1].replace(/^export /gm, "");
  class Node {
    constructor(tag = "div", label = "") {
      this.tag = tag; this.textContent = label; this.children = []; this.style = {};
      this.classList = { toggle() {} };
    }
    replaceChildren(...nodes) { this.children = nodes; }
    append(...nodes) { this.children.push(...nodes); }
    querySelector(tag) { return this.children.find(node => node.tag === tag); }
    focus() {}
    click() { this.onclick?.(); }
    setAttribute() {}
  }
  const nodes = new Map();
  const get = id => { if (!nodes.has(id)) nodes.set(id, new Node()); return nodes.get(id); };
  const doc = { documentElement: {}, getElementById: get, createElement: tag => new Node(tag), querySelector: get };
  new Function("document","navigator","Option","globalThis",script)(
    doc,{language:"en-US"},function Option(label, value) { return Object.assign(new Node("option", label),{ value }); },{location:{hash:"#receipts"}}
  );
  const answer = get("answer");
  const question = () => answer.querySelector("strong").textContent;
  const click = label => {
    const button = answer.children.find(node => node.tag === "button" && node.textContent === label);
    assert.ok(button,label); button.click();
  };
  assert.equal(get("worlds").children.length,4);
  assert.equal(get("score").textContent,"3 / 4 trials");
  assert.equal(question(),"Receiver history?");
  strict.cases.forEach(row => {
    click(row.facts.history);
    assert.equal(question(),row.allow[0] === "confirm" ? "✓ Contract met" : "✓ Contract not met");
    click("Start again");
  });
  get("fix").click();
  assert.equal(get("score").textContent,"4 / 4 trials");
  get("clear").click();
  assert.equal(get("score").textContent,"3 / 4 trials");
  get("preset").onchange({target:{value:"receipt-at-least"}});
  assert.equal(get("score").textContent,"4 / 4 trials");
  assert.equal(question(),"Latest receipt?");
  get("language").click();
  assert.equal(doc.documentElement.lang,"zh-CN");
  assert.equal(question(),"最新回执？");
  await get("file").onchange({target:{files:[{size:100,text:async()=>JSON.stringify(weak)}]}});
  assert.equal(get("error").textContent,"");
  assert.equal(get("receipt-guide").hidden,true);
  assert.equal(get("preset").children.at(-1).textContent,"本地数据");
});
