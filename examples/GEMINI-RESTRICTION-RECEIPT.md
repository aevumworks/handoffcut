# Compose independently mandatory tool restrictions without widening them

[Gemini CLI issue #31072](https://github.com/google-gemini/gemini-cli/issues/31072)
raises a question about multi-hook composition. The pinned upstream
merge method documents its **additive enablement** semantics: names are
unioned, while explicit NONE wins. That is not automatically wrong for
hooks intended to enable additional tools. It does not implement a
different policy in which each independent list is a mandatory restriction.

This replay executes the actual extracted merge method from
[65067659](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src/hooks/hookAggregator.ts),
with only three inert mode constants supplied. Four invented names
generate 256 ordered pairs of independently declared restriction sets.
When interpreted under the explicitly different **intersection policy**:

* 15 pairs match exactly;
* 240 candidate unions contain names outside the intersection;
* the empty/empty pair is ambiguous without explicit NONE;
* all16 explicit NONE controls match, and the independent exact and
  more-restrictive controls distinguish safe scope from exact equality.

This is exhaustive only for those finite fictional sets. No actual tool,
provider, hook command, external payload or user permission is exercised.
The upstream reporter has a candidate; this is a separate defensive
receipt, not an upstream bug fix, exploit or automatic replacement.

```javascript
import {restrictionReceipt} from './tool-restriction-receipt.mjs';
const result = restrictionReceipt(approvedBaseRoster, mandatoryRestrictions, observedConfig);
```

The approved base roster and constraints must be independently obtained
and explicitly marked restrictive. Undefined lists mean no additional
local restriction; explicit empty approved lists forbid every name.
An observed missing/empty list under AUTO or ANY is ambiguous, not proof
of denial. Explicit NONE is the separate no-tools control. Results
distinguish exact equality, within-approved subset, extras, missing names
and ambiguity; they do not infer that the provider actually enforced
a selection, inspect execution, govern approval, or define additive hooks.
No policy or tool configuration is changed by the receipt.

[Normalized native observations](gemini-restriction-observed.json)
contain only invented names and counts.
