# Gemini CLI Markdown chat export can lose tool-call block boundaries

[Gemini CLI issue #31124](https://github.com/google-gemini/gemini-cli/issues/31124)
reports adjacent tool calls and responses becoming invalid JSON blocks.
The original reporter offered a fix; no duplicate upstream submission.

The native replay imports the actual pinned
[exporter](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/cli/src/ui/utils/historyExportUtils.ts)
under Node 24, writes JSON and Markdown using its own export function to
a temporary directory, and verifies JSON history exactly. Six fictional
cases: separate-turn tools and explicit separator controls preserve all
blocks; adjacent parallel calls/responses produce two invalid apparent
blocks and zero parseable tool blocks instead of four. Text directly
before or after a tool also fails the receiver check. Consecutive plain
text fragments preserve their original joined sentence.

The standard-library receipt compares typed ordered tool command/response
objects and their narrow serializer-specific Markdown blocks
with literal JSON equality. It does not render Markdown or prove that
arbitrary prose originated from a tool; instead it refuses source text
containing reserved heading/fence syntax (including split fragments).
It deliberately checks only this observed format; it is not a general
Markdown parser, privacy review, or a production Gemini change.

```sh
curl -fsSL https://raw.githubusercontent.com/google-gemini/gemini-cli/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/cli/src/ui/utils/historyExportUtils.ts -o historyExportUtils.ts
node examples/gemini-chat-export/replay.mjs historyExportUtils.ts > native.json
python -S -B examples/gemini-chat-export/check_native.py native.json
python -S -B -m unittest test_gemini_markdown_tool_receipt
```

For machine-readable handoff use the verified JSON export, not an
unvalidated Markdown log. No API, account, or real conversation used.

## Produce a deterministic audit Markdown from the authoritative JSON

If a Markdown handoff is useful for review, use the actual JSON export
as the source of truth. `chat_audit_markdown.py` emits one fenced JSON
object per turn, retaining every part and unknown field. It preserves the
source JSON number lexemes (including integers beyond JavaScript's safe
range and high-precision decimals) rather than round-tripping through a
float. Literal backticks within JSON strings are escaped so they cannot
close the fence. No user text is interpreted as a command or link.
It refuses duplicate keys, malformed JSON, incorrect source pins and
oversized input. This is an alternate audit view, not the regular
Gemini Markdown styling, and it is not a redaction or privacy tool.

```sh
python -S -B chat_audit_markdown.py render history.json --require-source-sha256 <independent-source-pin> > audit.md
python -S -B chat_audit_markdown.py verify history.json --require-source-sha256 <independent-source-pin> --delivered audit.md
```

The verifier requires the exact deterministic bytes (not equivalent
Markdown formatting). Use a shell that preserves stdout bytes. Exit 0
means exact match, 1 means content differed, 2 means invalid/unavailable
input. Source files are always read-only; the tool's stdout is the only
render output. Keep the JSON and audit Markdown private unless separately
approved for sharing. The six native exporter cases independently read
back every parsed audit turn, including the parallel tool-call failure
case. Three additional tests cover unknown fields, high-precision numbers,
reserved syntax and pin validation.
