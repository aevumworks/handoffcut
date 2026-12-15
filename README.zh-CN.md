# HandoffCut · Agent 交接检查器

[在线试玩](https://aevumworks.github.io/handoffcut/) · [下载离线版](https://github.com/aevumworks/handoffcut/releases/download/v0.1.0/handoffcut.html) · [实验与复现](study/README.md) · [English](README.md)

两份交接都写着「接着做」。一位用户已经要求暂停，另一位希望继续。如果只能看到这三个字，接手者至少会判断错一次。HandoffCut 能找出这些冲突，给出必要的补充信息，并生成一棵按需追问的决策树。

## 30 秒复现：发了两次，还是只记了两次？

[打开回执演示](https://aevumworks.github.io/handoffcut/#receipts)。A、B、C 最新回执相同：A 发了一次，B 发了一次但记录重复，C 实际把**同一版本**发了两次；D 是版本发错的反例。只看最新回执最多答对 3/4。展开接收端历史，或把样例切换为「至少一次」，看看判定为何不同。

不调用模型或 API。离线可运行 `node examples/receipt-replay.mjs`。这是四个合成案例的理论上限，不是模型准确率，也不保证生产环境恰好交付一次。

## 亲手试一遍

1. 打开在线版或下载单文件网页。选择「继续还是暂停」，两个任务组各自有解，合在一起最多完整答对一组。
2. 勾选「暂停指令」。原来相同的输入现在可以区分，两组都有解。
3. 切换到「DC-Bench · 跨题冲突」。分别勾选上一步、倒数第六步、倒数第七步。前两处记录仍然相同，直到找回第七步才足够区分这两组样本。页面显示的是原始记录的摘要值。
4. 选择「发布检查」，对比固定保留三个字段与按任务类型追问两个字段的差别。可以导入本地 JSON，导出最优计划。网页不会上传样本。

## 接入自己的工作流

准备 Node.js 20 或更高版本。只有独立验算需要 Python 3.10 或更高版本，均无需第三方依赖。

```sh
node cli.mjs ceiling examples/cross.json
node cli.mjs ceiling examples/cross.json paused
node examples/regression.mjs
node cli.mjs compile examples/release.json > plan.json
node cli.mjs resume plan.json examples/seen.json
python verify.py examples/release.json plan.json
```

第一条命令故意展示冲突，退出码为 1。第二条加入暂停标志后退出码为 0。第三条演示两个版本虽然同为 6/8，却在不同的任务上丢失了信息。

按[输入样例](examples/cross.json)准备记录。把决策时实际可见的全部状态写进 `handoff`，把能补查的字段放到 `facts`，为每个字段指定正整数成本。用 `allow` 列出所有正确动作，必要时区分动作参数。每条记录有独立的 `id`。必须全部答对才得分的一组记录共用 `trial`。计划包含原始交接内容，私有样本和计划都请留在本地。

字段成本相同时，求解器会找出最少需要固定保留的字段，以及最坏情况下要追问几次。它只给出建议，不能直接执行动作。已知路径的新组合仍可能被归入旧样本。未见过的交接或路径值应交给调用方继续核验。详细限制见[英文说明](README.md)。

## 研究结果

在 [DC-Bench 固定版本](https://huggingface.co/datasets/dc-bench-memory/dc-bench/tree/52512929c51b722a80d0b452dd6af67c07d3f8c7) 的 800 对合成任务中，2k 历史预算下有 427 对输入逐字相同而正确答案互斥。另有两道不同题共享同一输入，至少再损失一分。只看发布输入、对相同输入始终作相同选择的查表策略，最多完整答对 **372 对**。

我们用已知标签构造查表策略，逐题验证了这个上限可达。把步骤编号和总步数隐去后，上限降到 280 对。这是对固定题集可区分性的研究，无法据此推算真实模型的准确率。详见[研究记录](study/README.md)、[数据许可](NOTICE.md)和[代码许可](LICENSE)。
