# Go SDK: role presence across a JSON handoff

A small offline replay with the actual `github.com/openai/openai-go/v4@v4.16.1` (Go 1.26.10, Linux amd64). No model request, API key, or network request is made by the program. Dependency installation requires the normal Go module download.

The motivation is [openai-go #564](https://github.com/openai/openai-go/issues/564). This is a local observation of the SDK's response type, not a proposed change to its API contract.

## Reproduce

In an empty directory, run:

```sh
go mod init fixture.example/handoff
go get github.com/openai/openai-go/v4@v4.16.1
```

Save as `main.go`:

```go
package main
import (
    "encoding/json"
    "fmt"
    openai "github.com/openai/openai-go/v4"
)
func main() {
    for _, raw := range []string{`{}`, `{"role":null}`, `{"role":""}`, `{"role":"assistant"}`} {
        var d openai.ChatCompletionChunkChoiceDelta
        if e := json.Unmarshal([]byte(raw), &d); e != nil { panic(e) }
        saved, e := json.Marshal(d)
        if e != nil { panic(e) }
        fmt.Printf("input=%s value=%q valid=%t raw=%q original=%s saved=%s\n",
            raw, d.Role, d.JSON.Role.Valid(), d.JSON.Role.Raw(), d.RawJSON(), saved)
    }
}
```

Run `go run .`. Two independent executions of this program returned identical output on 2026-12-25.

| Synthetic input | Role value | JSON.Role.Valid() | JSON.Role.Raw() (Go quoted) | Saved role |
|---|---|---|---|---|
| omitted | empty | false | `""` | empty |
| null | empty | false | `"null"` | empty |
| empty string | empty | true | `"\"\""` | empty |
| assistant | assistant | true | `"\"assistant\""` | assistant |

The entire ordinary marshaled object for the first three inputs was identical:

```json
{"audio":{"id":"","data":"","expires_at":0,"transcript":""},"content":"","function_call":{"arguments":"","name":""},"refusal":"","role":"","tool_calls":null}
```

For the fourth input, only `role` changed to `"assistant"`. In all four cases `RawJSON()` returned the original input exactly.

## Handoff implication

For these four deliberately selected inputs, the typed value, ordinary JSON reserialization, and validity boolean each distinguish at most 2, 2, and 2 cases respectively. The pair (typed value, validity) distinguishes three, and the raw field representation distinguishes all four. A receiver that needs source field presence must capture that evidence before discarding the response metadata. If it only needs the semantic role, the ordinary typed field may suffice. Avoid storing unrelated raw response content just to recover one field.

These are synthetic JSON inputs, not assertions that a provider emits or accepts null or empty roles. The experiment demonstrates a local serialization boundary, not a service fault or general round-trip guarantee. No change is proposed to the upstream SDK.
