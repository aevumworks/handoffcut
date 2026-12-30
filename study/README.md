# When two different tasks share one prompt

[Native Agents SDK memory publication](agents-memory-publication/README.md): independently compare source, side store and the next prompt receiver; a matched store can still recover an empty or older workspace summary.

**[Try the case in your browser](https://aevumworks.github.io/handoffcut/) · [Raw counts](ceilings.json) · [Recovery costs](results.json) · [Data credit](../NOTICE.md)**

On the pinned DC-Bench 2k history view, a deterministic reader that sees only the supplied input can get **at most 372 of 800 pairs** completely right. A lookup table built from the labels attains that number. This is an in-sample information limit. There are no new model runs in this study.

## The extra lost pair

A pair earns one point only if **both** histories get a valid next action. In 427 pairs the two prompt strings are identical and their valid answers are disjoint. That leaves at most 373. There is one more conflict *between different pairs*.

| Pocketflow history | Same SHA-256 prefix | Valid action | Native click indices |
| --- | --- | --- | --- |
| N5a89faf5B | 529fea921fa7 | `browse` | 2 or 10 |
| N76cf1eb1B | 529fea921fa7 | `wizard.battery` | 8 |

The menus and native answer mappings match as well. A single response cannot earn both points. Dropping either of these trials after the 427 forced losses makes the remaining groups jointly satisfiable. Intersect valid replies per identical input and select one reply per group. The [independent checker](ceiling.py) replays such a table using the native replies, without any trial IDs at prediction. This closes the gap between the upper bound and an attainable score.

In the [four-record example](../examples/pocketflow.json), disclosing the last step or the sixth previous step does nothing. The **seventh** previous step separates these cases. This tests equality of evidence only. A digest is useful for demonstrating distinguishability, but does not tell a language model what an event meant.

## Conditions

| Published L2 view or variant | Locally impossible pairs | Extra lost pairs | Exact joint optimum | Lookup replay |
| --- | ---: | ---: | ---: | ---: |
| Step | 350 | 0 | 450/800 | 450/800 |
| 2k history | 427 | 1 | **372/800** | **372/800** |
| 2k with step counters masked, our ablation | 520 | 0 | 280/800 | 280/800 |
| DC-Ledger events | 0 | 0 | 800/800 | 800/800 |
| Full history | 0 | 0 | 800/800 | 800/800 |

The [dataset](https://huggingface.co/datasets/dc-bench-memory/dc-bench) has eight synthetic domains, with 100 pairs each. We use the released `*_arms.jsonl` text, separately by domain, with identical menus and mappings required for shared prompts. The 2k condition is a **history budget**, estimated from characters and retaining at least one step. The rest of the prompt also includes task and current context. See the pinned [window code](https://github.com/dc-bench-memory/dc-bench/blob/ccd5fca193e3a46cee8efc6b01b6244ac179dd36/web/scaffold.py#L162-L202) and [native scoring](https://github.com/dc-bench-memory/dc-bench/blob/ccd5fca193e3a46cee8efc6b01b6244ac179dd36/modalities/run_v3.py#L122-L216).

**Exploratory ablation.** We remove numbers in the step headings and the total-steps prefix using the two exact substitutions in [ceiling.py](ceiling.py). All 93 newly identical pairs belong to the omission category. The original cross-pair loss no longer costs a separate point. Literal differences in the retained prompts can be as slight as a counter. We have no evidence that a particular model exploits that cue.

## Can we recover a decision?

For each history, count backwards from the most recent recorded step. Offer eight bands of past observations and actions, excluding indices. The bands cover steps 1, 2, 3–4, 5–8, 9–16, 17–32, 33–64 and 65 onwards. Each costs one **read**, regardless of length. Missing steps are observable. An exact lookup can use differences in length or formatting. The compiler sees the domain and released prompt as the base handoff.

| Base | Cheapest global fixed set | Worst reads with a question tree | Minimum individual errors after holding out one domain at a time |
| --- | ---: | ---: | ---: |
| Step | 7 | 1 | 0/1,600 |
| 2k history | 6 | 2 | 4/1,600 |
| DC-Ledger events | 0 | 0 | 0/1,600 |
| Full history | 0 | 0 | 0/1,600 |

The first two columns fit the full labeled sample. The tree can tailor the question to a known handoff. It can memorize prompt identity. In the last column we choose a **fixed set of bands** on seven domains, project the eighth onto those bands, and count residual row errors even with the best lookup on that domain. Repeat eight times. This tests transfer of a field selection only. It does not evaluate a learned reader on unseen inputs. No token, cost-in-dollars or latency savings follow from these read counts.

## Reproduce

Use Node.js 20+ and Python 3.10+ with standard libraries. Run from the project root. Allow about 400 MB for the pinned public inputs. Only the download step needs network access. The cache and plans stay local.

```sh
python study/download.py dc-cache
python study/ceiling.py dc-cache
python study/pocketflow.py dc-cache
mkdir plans
node study/measure.mjs dc-cache plans > measured.json
python study/crosscheck.py dc-cache plans measured.json
```

[measure.mjs](measure.mjs) computes the four original conditions in JavaScript. [crosscheck.py](crosscheck.py) rebuilds the inputs in Python, checks the witnesses and verifies the fixed lower bounds and decision trees. [ceiling.py](ceiling.py) separately checks the 40-file manifest, native input mappings and attainable pair scores, including the counter ablation. It deliberately checks the simple conflict shape observed in this snapshot. The general solver in [core.mjs](../core.mjs) also handles multiple interacting conflicts.

```sh
python study/exhaustive.py
node study/joint.mjs
```

The first command checks 2,401 four-row tables with nonempty subsets of three actions under three weight settings. All 7,203 plans verified. The second enumerates all 27 deterministic assignments on three observable values for each of five layouts and 2,401 menus. The joint solver matched all 12,005 optima. The within-trial bound was loose on 4,518 of them. These are exhaustive checks of those small spaces, not a frequency estimate in deployed systems.

## Scope and prior work

The guarantee assumes a single deterministic mapping within a domain. External memory, trial-order information, additional tool calls or coordinated replies change the experiment. Independent stochastic draws can sometimes get both sides of identical prompts right. An 800/800 lookup ceiling establishes only the absence of these exact contradictions. Real readers may do much worse.

The [original DC-Bench paper](https://arxiv.org/abs/2612.01503) defines paired recoverability and action tests. The [2012 comparative study of tests for many-valued decisions](https://annals-csis.org/proceedings/2012/pliks/140.pdf) covers conflicting subtables and distinguishing attributes. [Weighted decision trees](https://arxiv.org/abs/2304.10594) and [rate–distortion analysis of context compaction](https://arxiv.org/abs/2607.08032) provide further background. We build on those ideas. Our contribution is a reproducible analysis of cross-trial collisions, a joint scoring tool and a workflow that turns observed failures into checkable repairs.

Data and derived examples are credited in [NOTICE.md](../NOTICE.md).

## Local queue observation contract

The [queue observation replay](QUEUE-OBSERVATION.md) distinguishes a
readiness observer from delivery of required event identities. It
includes a local trace checker with explicit coverage and abstention.
