# Related work and what is still testable

These are proximal papers and protocol documentation, not evidence of novelty.
- [LIMBO](https://arxiv.org/abs/2609.29095) separates completion claims from independent effect logs and counts duplicate side effects.
- [RetryBench](https://arxiv.org/abs/2610.15884) uses scenarios with shared visible context but different hidden outcomes, separating authorization, duplication, and completion.
- [Entity Binding Failures](https://arxiv.org/abs/2606.30531) identifies wrong entities even when tool selection is correct, including recipient, thread, and artifact confusion.
- [Safe Continuation](https://arxiv.org/abs/2612.02524) formalizes indistinguishable observations with contradictory safe continuations.
- [SABench](https://arxiv.org/abs/2610.34167) evaluates task progress separately from unauthorized side effects.
- [A2A task lifecycle](https://a2a-protocol.org/v1.0.1/topics/life-of-a-task/#tracking-artifact-mutation) illustrates changes to task and artifact identifiers even when names are reused.

We fix the intended request and vary only the receipt evidence available after
execution. Split-witness controls challenge both an overly strict one-row matcher
and overly loose field matching. The study does not claim to be the first
terminal-state benchmark, identity benchmark, or task receipt. We have not found
a prior study covering exactly this protocol, but that is not a proof of novelty.
