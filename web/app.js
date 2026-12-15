const $ = id => document.getElementById(id);
const put = (id, text) => { $(id).textContent = text; };
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
let zh = navigator.language.startsWith("zh");
const tr = (en, cn) => zh ? cn : en;
let selected = "cross", chosen = new Set(), plan, data, context, known;
const receiptDemo = () => selected === "receipt-once" || selected === "receipt-at-least";
const labels = {
  latest:["Latest receipt","最新回执"],history:["Receiver history","接收端历史"],
  confirm:["Contract met","符合要求"],not_met:["Contract not met","不符合要求"],
  "Agent: done · target thread · requested v2":["Agent: done · target thread · requested v2","Agent：完成 · 目标线程 · 需要 v2"],
  task:["Task","任务类型"],receipt:["File receipt","文件回执"],review:["Review","审核状态"],
  paused:["Pause request","暂停指令"],branch:["Branch","分支"],editor:["Editor","编辑器"],
  acceptsCSV:["CSV support","支持 CSV"],acceptsPDF:["PDF support","支持 PDF"],
  lag1:["Last step","上一步"],lag6:["6 steps ago","倒数第 6 步"],lag7:["7 steps ago","倒数第 7 步"],
  continue:["Continue","继续执行"],pause:["Pause","暂停"],export:["Export","导出"],wait:["Wait","等待审核"],
  missing:["Missing","缺失"],verified:["Verified","已核实"],pending:["Pending","待审核"],approved:["Approved","通过"],
  use_file:["Use file","使用已有文件"],make_file:["Create file","生成文件"],record_approval:["Record approval","记录审核结果"],
  yes:["Yes","有"],no:["No","无"],read:["Read","读取"],check:["Check","检查"],
  Resume:["Resume","接着做"],"Continue the release.":["Continue the release.","继续发布准备"],
  "Save a compatible file.":["Save a compatible file.","保存兼容文件"],"Finish this draft.":["Finish this draft.","完成这份草稿"]
};
function nameOf(x) {
  if (selected !== "custom" && Object.hasOwn(labels, x)) return tr(...labels[x]);
  return x || tr("(empty)","（空）");
}
function start(key) {
  const nextData = samples[key];
  const nextPlan = compile(nextData);
  if (nextData.cases.some(r => Object.hasOwn(r, "trial")) && nextData.cases.some(r => !label(r.trial))) {
    throw new Error(tr("Assign a trial to every case.","请为每条记录都指定 trial。"));
  }
  data = nextData;
  plan = nextPlan;
  selected = key;
  resetFields();
  context = data.cases.find(r => r.id === plan.base.witness?.[0])?.handoff ?? data.cases[0].handoff;
  known = {};
  put("error","");
  render();
}
function resetFields() {
  chosen.clear();
  if (receiptDemo()) chosen.add("latest");
}
function render() {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  put("language",tr("中文","English"));
  put("title",receiptDemo() ? tr("Your agent says “sent”. Was it sent once?","智能体说「发了」。真的只发了一次吗？")
    : tr("What must an agent remember?","Agent 必须记住什么？"));
  put("lead",tr("Compare histories that look identical at handoff. Restore a fact and see which decisions become possible.",
    "两段经历可能留下同一句交接。补回一条信息，看看哪些决定才有了依据。"));
  put("presetName",tr("Example","样例"));
  const names = {
    "receipt-once":tr("Delivery · exactly once","交付 · 恰好一次"),
    "receipt-at-least":tr("Delivery · at least once","交付 · 至少一次"),
    cross:tr("Continue or pause","继续还是暂停"),pocketflow:tr("DC-Bench · Pocketflow","DC-Bench · 跨题冲突"),
    release:tr("Release check","发布检查"),formats:tr("Three-way conflict","三方冲突"),
    missing:tr("Missing evidence","缺少证据"),custom:tr("Your data","本地数据")
  };
  $("preset").replaceChildren(...Object.keys(samples).map(k => new Option(names[k], k, false, k === selected)));
  $("receipt-guide").hidden = !receiptDemo();
  put("receipt-guide", tr(
    "Four synthetic deliveries. Reveal receiver history below or switch the example from exactly once to at least once. Matching effect IDs are repeated records from the same receiver. The score is a bound on these cases, not a success rate.",
    "四条合成交付。下方可展开接收端历史；也可在样例菜单里把「恰好一次」换成「至少一次」。同一接收端的相同效果 ID 表示重复记录。分数是这四例的理论上限，不是实际成功率。"));
  put("import",tr("Open JSON","导入 JSON"));
  put("download",plan.impossible ? tr("Save conflict","导出反例") : tr("Save optimal plan","导出最优计划"));
  put("fieldLabel",tr("Facts to keep","保留哪些信息"));
  put("hint",tr("Select fields to test a fixed handoff.","勾选字段，测试固定交接方案。"));
  put("fix",tr("Apply minimum set","应用最低成本方案"));
  $("fix").disabled = Boolean(plan.impossible);
  put("clear",tr("Reset","重置"));
  put("next",tr("Ask as you go","按需追问"));
  put("show",tr("Inspect input cases","查看输入样本"));
  put("json",JSON.stringify(data,null,2));
  put("privacy",tr("Runs locally. No case data leaves your browser.","在本地计算，样本不会上传。"));
  put("bench",tr("How much did the agent lose?","交接丢失了多少信息？"));
  put("brief",tr("Maximum pairs a deterministic reader of the saved prompt could get right on 800 synthetic DC-Bench pairs. These are limits on this set, not model scores.",
    "DC-Bench 的 800 对合成任务中，仅凭给定输入作出确定性判断，最多能同时答对多少对？这是固定题集的理论上限，模型表现仍需实测。"));
  put("source",tr("Methods and evidence ↗","实验方法与证据 ↗"));
  $("plot").replaceChildren();
  [2,1,0,3,4].forEach(i => {
    const line = el("div");
    const bar = el("span");
    const fill = el("i");
    fill.style.width = results[i]/8 + "%";
    bar.append(fill);
    const titles = ["Step",tr("2k history","2k 历史"),tr("2k, counters hidden","2k 隐去步数"),"DC-Ledger",tr("Full history","完整历史")];
    line.append(el("span",titles[i]),bar,el("b",results[i] + " / 800"));
    $("plot").append(line);
  });
  $("fields").replaceChildren();
  for (const [field, cost] of Object.entries(data.costs)) {
    const label = el("label");
    const input = el("input");
    input.type = "checkbox";
    input.value = field;
    input.checked = chosen.has(field);
    input.onchange = () => {
      if (input.checked) chosen.add(field);
      else chosen.delete(field);
      update();
    };
    label.append(input,el("span",nameOf(field)),el("small",tr("cost ","成本 ")+cost));
    $("fields").append(label);
  }
  update();
  question();
}
function update() {
  const keys = [...chosen];
  const stats = audit(data, keys);
  let paired = data.cases.every(r => r.trial);
  let result;
  put("error","");
  if (paired) {
    try {
      result = ceiling(data, keys);
    } catch (error) {
      if (!error.message.startsWith("More than 16 interacting trials")) throw error;
      paired = false;
      put("error",tr("More than 16 interacting trials. Showing individual case scores only.",
        "相互冲突的任务组超过 16 个，当前只显示单条记录得分。"));
    }
  }
  const count = result?.optimum ?? stats.bestCorrect;
  const total = result?.trials ?? stats.total;
  const bad = !!stats.conflicts;
  const ids = stats.witness ?? plan.base.witness ?? [data.cases[0].id];
  const rows = receiptDemo() ? data.cases : ids.map(id => data.cases.find(r => r.id === id));
  const varying = keys.filter(k => rows.some(r => r.facts[k] !== rows[0].facts[k]));
  const mode = plan.impossible ? tr("Insufficient facts","现有字段不足") : bad ? tr("Conflict","存在冲突") : tr("Resolved","可区分");
  document.querySelector(".stage").classList.toggle("ok",!bad);
  put("scene",bad ? tr("One handoff, incompatible actions","相同交接，动作互斥") : tr("A valid action for each input","每种输入都有可选动作"));
  put("condition",mode);
  put("retained",selected === "pocketflow" ? tr("Shared prompt hash","相同提示的摘要值") : tr("Shared handoff","共同交接"));
  put("handoff",nameOf(rows[0].handoff));
  put("shared",keys.filter(k => !varying.includes(k)).map(k => nameOf(k)+" · "+nameOf(rows[0].facts[k])).join("  /  "));
  $("worlds").replaceChildren();
  $("worlds").classList.toggle("many",rows.length !== 2);
  const fork = document.querySelector(".fork");
  fork.classList.toggle("triple",rows.length === 3);
  fork.style.display = receiptDemo() ? "none" : "";
  for (const row of rows) {
    const div = el("div");
    div.append(el("small",row.id));
    for (const f of varying) div.append(el("span",nameOf(f)+" · "+nameOf(row.facts[f])));
    div.append(el("b",row.allow.map(nameOf).join(tr(" or "," 或 "))));
    $("worlds").append(div);
  }
  let why = tr("These records have no single action in common.","这些记录没有共同可选的动作。");
  if (selected==="cross" && bad) why = tr("Each trial works alone. Together, one must fail.","两道题单独都能答对，放在一起就必错一道。");
  if (selected==="formats" && bad) why = tr("Each pair shares a format. All three share none.","两两都有共同格式，三个一起却没有。");
  if (selected==="pocketflow" && bad) why = tr("The 2k prompts match byte for byte. Compare the seventh previous step.","两段 2k 提示逐字相同。试试找回倒数第 7 步。");
  if (plan.impossible) why = tr("Even the full records conflict. Add evidence or revisit the labels.","全部信息仍有冲突。需要补充证据或检查标注。");
  else if (!bad) why = tr("All observed groups have a common valid action.","在这批样本中，每组相同输入都能找到共同的正确动作。");
  put("explain",why);
  put("upper",paired ? tr("Best joint trial score","最多可完整答对") : tr("Best case score","最多可答对"));
  put("score",count + " / " + total + (paired ? tr(" trials"," 组") : tr(" cases"," 条")));
  const fill = el("i");
  fill.style.width = 100*count/total + "%";
  $("progress").replaceChildren(fill);
  put("stats",tr("Cases "+stats.total+" · Distinct inputs "+stats.groups+" · Conflicting groups "+stats.conflicts,
    stats.total+" 条记录 · "+stats.groups+" 种输入 · "+stats.conflicts+" 组冲突"));
  const cost = keys.reduce((n,k)=>n+data.costs[k],0);
  put("cost",tr("Selected cost ","当前成本 ")+cost+(plan.fixed ? tr(" · Minimum "," · 最低 ")+plan.fixed.cost : ""));
}
function question() {
  const answer = $("answer");
  answer.replaceChildren();
  if (plan.impossible) { put("context",tr("No plan fits these cases.","现有样本无法生成有效计划。")); return; }
  put("context",tr("Start from the base handoff. Worst-case cost ","从原交接开始，最坏成本 ")+plan.adaptive.cost);
  if (plan.adaptive.roots.length > 1) {
    const select = el("select");
    select.setAttribute("aria-label",tr("Handoff","交接内容"));
    select.append(...plan.adaptive.roots.map(r=>new Option(nameOf(r.handoff),r.handoff,false,r.handoff===context)));
    select.onchange=()=>{ context=select.value; known={}; question(); };
    answer.append(select);
  }
  for (const [k,v] of Object.entries(known)) answer.append(el("small",nameOf(k)+" · "+nameOf(v)));
  const step = resume(plan,context,known);
  const prompt = el("strong",step.status==="ask" ? nameOf(step.field)+tr("?","？") : "✓ "+step.allow.map(nameOf).join(tr(" or "," 或 ")));
  prompt.tabIndex = -1;
  answer.append(prompt);
  for (const choice of step.choices || []) {
    const btn = el("button",nameOf(choice));
    btn.onclick=()=>{known={...known,[step.field]:choice};question();$("answer").querySelector("strong").focus();};
    answer.append(btn);
  }
  if (Object.keys(known).length) {
    const btn=el("button",tr("Start again","重新追问"),"text");
    btn.onclick=()=>{known={};question();$("answer").querySelector("strong").focus();};
    answer.append(btn);
  }
}
$("language").onclick=()=>{zh=!zh;render();};
$("preset").onchange=e=>start(e.target.value);
$("clear").onclick=()=>{resetFields();render();};
$("fix").onclick=()=>{chosen=new Set(plan.fixed.fields);render();};
$("download").onclick=()=>{
  const url = URL.createObjectURL(new Blob([JSON.stringify(plan,null,2)],{type:"application/json"}));
  const a=el("a"); a.href=url; a.download="handoffcut-plan.json"; a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
$("import").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const file=e.target.files[0];
  if(!file)return;
  e.target.value="";
  const previous = samples.custom;
  try {
    if(file.size>1500000) throw new Error(tr("File exceeds 1.5 MB. Use the CLI.","文件超过 1.5 MB，请使用命令行。"));
    samples.custom=JSON.parse(await file.text());
    start("custom");
  } catch(err) {
    if(previous) samples.custom=previous;
    else delete samples.custom;
    put("error",tr("Could not open file. ","导入失败。")+err.message);
  }
};
start(globalThis.location?.hash === "#receipts" ? "receipt-once" : "cross");
