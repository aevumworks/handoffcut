# HandoffCut · Agent 交接检查器

[在线试玩](https://aevumworks.github.io/handoffcut/) · [下载离线版](https://github.com/aevumworks/handoffcut/releases/download/v0.1.0/handoffcut.html) · [实验与复现](study/README.md) · [English](README.md)

两份交接都写着「接着做」。一位用户已经要求暂停，另一位希望继续。如果只能看到这三个字，接手者至少会判断错一次。HandoffCut 能找出这些冲突，给出必要的补充信息，并生成一棵按需追问的决策树。

## 复现 SQLite 历史交接的漏记录

SQLite 文件结构正确、哈希不变，也可能缺少已提交的对话。运行以下试验，直接比较主文件副本与完整备份，另有同条数内容变化、多余记录和缺失证据等对照，无需模型或依赖：
```sh
python -S -B examples/try-sqlite-turn-snapshot.py
```
[六组机器可读结果](examples/try-sqlite-turn-snapshot-observed.json)。

## 一条命令验收流式结果和接收端交付

下载当前源码后，在仓库根目录运行（Python 3.10+ 含 SQLite，Node.js 20+，无需安装依赖或联网）：

```sh
python -S -B examples/try-stream-settlement.py
```

实际运行九组临时 SQLite 接收端实验，只有一次成功提交及其重复日志两组通过。
回滚、重复提交、错目标、错内容、导出不完整、流中断和缺少结束事件均拒收。
流事件是合成的归档观察，不是真实 API 调用；不派发或重试任务。
加 `--json` 输出机器可读报告，[预期结果](examples/try-stream-settlement-observed.json) ·
[接入自己的证据](REFERENCE.md#use-the-combined-stream-settlement-gate-on-your-own-admitted-evidence)。

## 不安装 SDK，体验工具完成与选择归属验收

```sh
python -S -B examples/try-tool-handoff.py
```

只需 Python 3.10+，不联网、不调用 API。九个临时合成观察通过实际 CLI
检查：原始参数完整但提前、重复或缺少完成事件时拒收；选中分支完成
不等于整个请求完成。所有结果都不授予工具派发权限。
[机器可读样例](examples/try-tool-handoff-observed.json) ·
[真实 SDK 离线实验证据](REFERENCE.md#a-returned-stream-may-have-emitted-incomplete-tool-argument-done-events)。

## 30 秒复现：发了两次，还是只记了两次？

[打开回执演示](https://aevumworks.github.io/handoffcut/#receipts)。A、B、C 最新回执相同：A 发了一次，B 发了一次但记录重复，C 实际把**同一版本**发了两次；D 是版本发错的反例。只看最新回执最多答对 3/4。展开接收端历史，或把样例切换为「至少一次」，看看判定为何不同。

不调用模型或 API。离线可运行 `node examples/receipt-replay.mjs`。这是四个合成案例的理论上限，不是模型准确率，也不保证生产环境恰好交付一次。

### 检查本地接收端回执

下载或克隆仓库后，在仓库目录用 Node.js 20 或更高版本运行（无需安装依赖）：

```sh
node cli.mjs receipt-summary examples/receiver-export.json
```

[样例](examples/receiver-export.json)把同一次正确交付记了两次。输出 `{"exactlyOnce":"unknown","atLeastOnce":"yes"}`：可以确认至少成功一次，重复记录不算第二次，但不完整的导出不能排除其他交付。只有独立确认导出覆盖范围内的全部已落定结果，才填 `"complete": true`；这个样例才会得到两个 `yes`。

自己的导出须预先限定同一操作、接收目标、文件版本和截止点。`effects` 数组填入接收端已核验并落定的全部已知结果（包括不匹配的结果），每条用 `{authority, effectId, matches}`：前两项是非空白字符串，`matches` 是布尔值。可省略布尔值 `complete`，默认视为覆盖不完整。程序会合并同一接收方分配的同一 ID，拒绝重复 ID 上相互矛盾的匹配结论；不同接收方的 ID 即便相同也不会合并。

结果只包含判断，不回显原始记录，不会上传、发件或重试。`unknown` 表示证据仍不足。退出码 `0` 表示完成判断，不代表交付成功；`2` 表示输入错误。可用 `-` 从标准输入读 JSON，单份输入最多 1,500,000 个 UTF-8 字节、4,096 条记录。程序不会核验证据来源、范围或完整性，也不会授予操作权限。详见[判定定义与边界](study/receipt-summary/README.md)。

### 从接收端数据库生成导出（SQLite 示例）

用 Python 3.10+、Node.js 20+ 运行[内存数据库样例](examples/receiver-sqlite.py)，不会创建数据库文件：

```sh
python examples/receiver-sqlite.py replay | node cli.mjs receipt-summary -
```

`replay` 的同一笔交付被记录两次，结果为 `yes / yes`；改成 `duplicate`，两笔已提交交付即使只有一笔有观察记录，结果也是 `no / yes`；`partial` 只能看到那条观察记录，结果为 `unknown / yes`；`wrong-version` 则是一笔正确加一笔错版本，结果为 `no / yes`。顺序均为「恰好一次 / 至少一次」。也可只运行 Python 命令查看导出的 JSON。

示例按同一操作、目标和截止序号筛选已提交的接收端结果，再拿实际版本跟预期版本比较，不丢弃错版本。用于自己的系统时，应采用接收端不可重复分配的结果 ID，而不是日志行号或入站请求编号。例如 [GitHub 重新投递时保留原来的 `X-GitHub-Delivery`](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks#use-the-x-github-delivery-header)，但这个编号不能说明接收端实际写入了几次。只有独立确认覆盖截至该截止点的所有结果后，才填 `complete: true`。这只是可改造的合成样例，不接外部服务，也不执行重试。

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

不安装依赖即可复验较大的独立冲突域：`node examples/try-joint-components.mjs`。虚构的 64/4,096 个评审任务分别运行“缺少证据”和“保留证据”两个条件，实际 CLI 的精确上界从 32/2,048 提高到 64/4,096；单个连通域超过 16 个交互试验仍明确拒绝计算。[五项实际验收结果](examples/try-joint-components-observed.json)。这是给定样本的确定性上界，不是 AI 准确率或已执行操作。

按[输入样例](examples/cross.json)准备记录。把决策时实际可见的全部状态写进 `handoff`，把能补查的字段放到 `facts`，为每个字段指定正整数成本。用 `allow` 列出所有正确动作，必要时区分动作参数。每条记录有独立的 `id`。必须全部答对才得分的一组记录共用 `trial`。计划包含原始交接内容，私有样本和计划都请留在本地。

字段成本相同时，求解器会找出最少需要固定保留的字段，以及最坏情况下要追问几次。它只给出建议，不能直接执行动作。已知路径的新组合仍可能被归入旧样本。未见过的交接或路径值应交给调用方继续核验。详细限制见[英文说明](README.md)。

## 研究结果

在 [DC-Bench 固定版本](https://huggingface.co/datasets/dc-bench-memory/dc-bench/tree/52512929c51b722a80d0b452dd6af67c07d3f8c7) 的 800 对合成任务中，2k 历史预算下有 427 对输入逐字相同而正确答案互斥。另有两道不同题共享同一输入，至少再损失一分。只看发布输入、对相同输入始终作相同选择的查表策略，最多完整答对 **372 对**。

我们用已知标签构造查表策略，逐题验证了这个上限可达。把步骤编号和总步数隐去后，上限降到 280 对。这是对固定题集可区分性的研究，无法据此推算真实模型的准确率。详见[研究记录](study/README.md)、[数据许可](NOTICE.md)和[代码许可](LICENSE)。

### 业务交付验收命令

`node cli.mjs delivery-gate approved.json receiver.json --require-contract-sha256 "$APPROVED_SHA256"`：独立批准的接收方、业务操作、目标和原始载荷 SHA-256 对照接收方实际结算导出。不依据 HTTP 200、重定向历史或客户端日志推断业务提交。返回 0 表示范围内恰好一次，1 表示失败或未知，2 表示证据不可用。重复观察同一效果且全部绑定一致才去重，冲突证据拒绝。命令只读本地 JSON，不发送请求、不决定重试；导出覆盖范围须由接收方独立确认。见[英文示例](REFERENCE.md#verify-your-own-admitted-delivery-export-without-dispatching-anything)。


工具名称流：原有 `tool_owner_receipt.py` 验收默认仍只接受首次名称。可在独立批准的单个调用声明内显式指定 `name_policy` 为 `stable`（重复完整名称必须一致）或 `append`（完整拼接名称必须一致），未知策略拒绝；调用 ID、选择/工具索引、参数摘要和终止事件独立核查保持不变。可加 `--require-plan-sha256` 固定批准文件的字节摘要。仅检查投影证据，不执行工具。

长任务轮询截止时间：真实 Gemini SDK 3.12.0 内部 helper 在模拟900秒期限后仍发请求，
且会接受迟到完成；当前检查的源码相同，没有确认公开调用链。独立 `polling_deadline.poll_until`
用单调时钟计入请求耗时、向调用方提供剩余预算、限制sleep及拒绝迟到结果。
`python -S -B examples/try-poll-deadline.py` 验证9个场景和800组组合，不调用API、不保证抢占阻塞传输。

[独立轮询期限验收](REFERENCE.md#independently-review-a-captured-polling-deadline)：
`poll_deadline_receipt.py approved.json trace.json --require-contract-sha256 HEX` 检查调用方独立记录的单调时钟请求和终态，
不依赖调度器自行宣布成功。真实 SDK 四组模拟三组不合格，独立适配器均通过；450组实际适配器轨迹与各项反例验证通过。

[Git 补丁与测试报告的独立验收](REFERENCE.md#bind-a-reviewed-git-patch-to-the-test-reports-exact-tree)：
`git_patch_receipt.py` 使用独立批准的契约，将补丁实测重放后的 Git tree 与测试报告所指 tree 比对。
真实 Git 测试拒绝字节摘要均正确、却描述旧版本的成功报告；保留脏工作区、未跟踪文件和原始索引。
不会运行报告里的测试命令、提交 PR，或证明报告中的测试真实发生。
