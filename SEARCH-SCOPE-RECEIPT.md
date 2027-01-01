# No matches is not proof that matching files were absent

When tooling switches between search frontends, the same include glob can
select different files. Motivation: [Gemini CLI #31185](https://github.com/google-gemini/gemini-cli/issues/31185).
This independent experiment does not run Gemini CLI or a model, and does
not send an upstream patch. It creates twelve disposable files containing
one literal marker, and runs three native search frontends on only that
fixture. No other filesystem paths or account data are searched.

| Actual local frontend | Exact path set, 12 patterns |
| --- | ---: |
| ripgrep 15.2.0 | 12/12 |
| GNU grep 3.11 `--include` | 3/12 |
| Git 2.56.1 plain pathspec | 8/12 |

The remaining 13 calls returned a different path roster, not a tool error.
Examples: alternative suffixes vanished under both fallbacks, a plain Git
pathspec `**/*.ts` omitted a root match, and `src/*.ts` admitted a deeper
file. The synthetic fixture includes a path with Chinese text and a space.
These are observed local tool semantics, not claims about all CLI flags,
operating systems or Gemini configurations.

## Review an explicitly approved matching-path roster

This receipt performs no directory traversal, file search or command execution.
Supply a fixed list of paths independently known to contain the relevant
match **before include filtering**, and the requested include pattern. The
observed list must come from the actual receiver/tool result, not be generated
from the approved list. For example:

```json
{"matching_paths":["app.ts","src/a.ts","src/b.tsx"],"include_pattern":"**/*.ts"}
```

The expected roster is `app.ts`, `src/a.ts`; a result containing only the
nested file fails. Use the independently approved plan digest:

```sh
python -S -B search_scope_receipt.py plan.json observed.json --require-plan-sha256 APPROVED_SHA256
```

0 exact path set, 1 missing or extra, 2 unavailable. The bounded subset
uses case-sensitive POSIX relative paths, `*`/`?` within one segment,
basename matching without slash, `**` whole segment (zero or more parent
segments, at least one descendant when terminal), and one group of literal
comma-separated alternatives. It rejects duplicate lists, dot/parent paths,
unsupported pattern syntax and ambiguous shapes. It does not interpret
ignore rules, symlinks, hidden-file policy, content or regex semantics,
actual access permissions, or paths outside the supplied roster. It is not
an agent search engine or a general ripgrep replacement.

```sh
python -S -B -m unittest test_search_scope_receipt
python -S -B search_scope_native.py
```

The local captured native results are preserved in
`search-scope-observed.json`. Offline tests check 120 independently derived
deep-roster glob cases plus actual CLI file controls and all 36 captured
native decisions. Native versions and distributions may differ, so the
recorded fixture is not silently replaced by a different runner's output.
