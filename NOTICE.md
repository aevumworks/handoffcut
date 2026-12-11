# Data attribution

HandoffCut code, original examples and explanations are available under the [MIT license](LICENSE). The following external material keeps its own license.

[DC-Bench, the Decision-Critical Memory Benchmark](https://huggingface.co/datasets/dc-bench-memory/dc-bench/tree/52512929c51b722a80d0b452dd6af67c07d3f8c7), by Leon Oks, Kelvin Li, Wei Lin, Dhruv Pendharkar, Leonid Karlinsky, Trevor Darrell and Roei Herzig (2026), is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [paper](https://arxiv.org/abs/2612.01503) and [upstream code](https://github.com/dc-bench-memory/dc-bench).

We selected four Pocketflow records, replaced their prompts and earlier events with short hashes, and retained the public identifiers and action labels. We also computed aggregate statistics, tested a change to the step counters and included a small conflicting-action example. The resulting data in `examples/pocketflow.json`, `study/ceilings.json`, `study/results.json` and the corresponding embedded data in the HTML demo are shared under CC BY 4.0. No upstream photographs, full trajectories or model weights are bundled. The authors have not endorsed this analysis.
