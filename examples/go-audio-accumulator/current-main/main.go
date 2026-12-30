package main

import (
	"encoding/json"
	"fmt"
	openai "github.com/openai/openai-go/v4"
)

func main() {
	type projected struct {
		Index                                        int64
		Finish, AudioID, Transcript, Data, HandoffID string
		Expires                                      int64
	}
	rows := map[string][]projected{}
	controls := map[string][]projected{}
	totals := map[string]int{}
	for _, n := range []int{1, 2, 3} {
		for _, late := range []bool{false, true} {
			for _, reverse := range []bool{false, true} {
				key := fmt.Sprintf("%d:%t:%t", n, late, reverse)
				acc := openai.ChatCompletionAccumulator{}
				push := func(choices []map[string]any) {
					body, _ := json.Marshal(map[string]any{"id": "fixture-completion", "object": "chat.completion.chunk", "created": 1, "model": "fixture", "choices": choices})
					var ch openai.ChatCompletionChunk
					if err := json.Unmarshal(body, &ch); err != nil {
						panic(err)
					}
					if !acc.AddChunk(ch) {
						panic(fmt.Sprintf("ordinary chunk refused: %s", key))
					}
					totals[key]++
				}
				indices := []int{}
				for i := 0; i < n; i++ {
					if reverse {
						indices = append(indices, n-1-i)
					} else {
						indices = append(indices, i)
					}
				}
				for _, stage := range []string{"start", "data", "stop", "late"} {
					if stage == "late" && !late {
						continue
					}
					choices := []map[string]any{}
					for _, i := range indices {
						delta := map[string]any{}
						c := map[string]any{"index": i, "delta": delta}
						switch stage {
						case "start":
							delta["role"] = "assistant"
							delta["audio"] = map[string]any{"id": fmt.Sprintf("audio_fixture_%d", i), "transcript": fmt.Sprintf("case%d-", i)}
						case "data":
							delta["audio"] = map[string]any{"data": "AAAA", "transcript": "complete"}
						case "stop":
							c["finish_reason"] = "stop"
							if !late {
								delta["audio"] = map[string]any{"expires_at": 1700000000 + i}
							}
						case "late":
							delta["audio"] = map[string]any{"expires_at": 1700000000 + i}
						}
						choices = append(choices, c)
					}
					push(choices)
				}
				direct := []map[string]any{}
				for _, i := range indices {
					direct = append(direct, map[string]any{"index": i, "finish_reason": "stop", "message": map[string]any{"role": "assistant", "audio": map[string]any{"id": fmt.Sprintf("audio_fixture_%d", i), "transcript": fmt.Sprintf("case%d-complete", i), "data": "AAAA", "expires_at": 1700000000 + i}}})
				}
				body, _ := json.Marshal(map[string]any{"id": "fixture-completion", "object": "chat.completion", "created": 1, "model": "fixture", "choices": direct})
				var response openai.ChatCompletion
				if err := json.Unmarshal(body, &response); err != nil {
					panic(err)
				}
				for _, c := range response.Choices {
					m := c.Message
					p := m.ToParam()
					controls[key] = append(controls[key], projected{c.Index, string(c.FinishReason), m.Audio.ID, m.Audio.Transcript, m.Audio.Data, p.OfAssistant.Audio.ID, m.Audio.ExpiresAt})
				}
				for _, c := range acc.Choices {
					m := c.Message
					p := m.ToParam()
					rows[key] = append(rows[key], projected{c.Index, string(c.FinishReason), m.Audio.ID, m.Audio.Transcript, m.Audio.Data, p.OfAssistant.Audio.ID, m.Audio.ExpiresAt})
				}
			}
		}
	}
	raw, _ := json.Marshal(map[string]any{"cases": rows, "controls": controls, "chunks": totals})
	fmt.Println(string(raw))
}
