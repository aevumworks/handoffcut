# A real SDK snapshot can lose both namespace and choice ownership

This is a closed, offline information-retention experiment using
the published OpenAI Java SDK `openai-java-core:5.12.1`. It extends
the observed additional-property loss in [openai-java #1550](https://github.com/openai/openai-java/issues/1550#issuecomment-8055986578).
It does not claim those synthetic extension fields are part of the API
contract and does not run any agent, tool, network request, or model.

The [Java source](JavaMetadataHandoff.java) builds four synthetic
stream histories. Two choices share tool index zero, and both receive
valid arguments in interleaved deltas. In setup and continuation,
call IDs, names and arguments are controlled. In continuation only,
a fictional `x_note` extension carries A and B, in either choice order
and at either the tool-call or nested-function level. Each case's
local archival classification explicitly requires the original association.

In the real 5.12.1 accumulator, both calls' IDs, names and `{}`
arguments are correct, but all four final two-call projections are
identical: the continuation extensions have disappeared. Even the
unordered sidecar list of notes is identical (A,B). If that is the
only retained information, a deterministic archival classifier must
confuse at least three cases.

| Retained observation | Maximum correct classifications |
| --- | ---: |
| Actual final two-call JSON only | 1/4 |
| Also the unordered note values | 1/4 |
| Also only the note assigned to choice 0 | 2/4 |
| Also only the field namespace | 2/4 |
| Both choice 0's note and the namespace | 4/4 |

Here we deliberately restrict the possible inputs to these four
histories: the two tags are distinct, both use the same namespace,
and A/B are the only possible values. Thus two unit-cost facts
suffice and neither alone is enough. Real streams can require more
fields and independently recorded provenance; this is not a universal
minimum, a provider capability claim, or a recommendation to send or retry
a request. Retain raw delta metadata only when needed and permitted.

## Reproduce

Using Java 21 and a local classpath containing
`com.openai:openai-java-core:5.12.1` plus its declared runtime dependencies
(obtain the classpath with your normal Maven dependency resolver):

```sh
java --class-path "$SDK_CLASSPATH" examples/JavaMetadataHandoff.java > cases.json
node cli.mjs ceiling cases.json
node cli.mjs ceiling cases.json unordered_values
node cli.mjs ceiling cases.json choice0_tag
node cli.mjs ceiling cases.json namespace
node cli.mjs ceiling cases.json choice0_tag namespace
node cli.mjs compile cases.json > plan.json
python verify.py cases.json plan.json
```

The first four ceiling commands intentionally exit 1. The combined
two-field check exits 0. The actual SDK replay on OpenJDK 21.0.13.1
reproduced byte-identical [captured JSON](java-metadata-handoff-observed.json)
twice; both the fixed and adaptive solver cost were 2, independently
verified with Python and by grouping all eight field subsets. The
Node regression checks the captured fixture; it does not execute
Java or download dependencies.

No external action is classified here. The synthetic labels stand
only for the locally expected original association.
