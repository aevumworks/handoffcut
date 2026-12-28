package main

import (
	"encoding/json"
	"fmt"
	openai "github.com/openai/openai-go/v4"
	"os"
)

type Check struct {
	Cut                 int  `json:"cut"`
	Interleaved         bool `json:"interleaved"`
	LateExpiry          bool `json:"late_expiry"`
	Choices             int  `json:"choices"`
	TerminalMatches     int  `json:"terminal_matches"`
	IDMatches           int  `json:"id_matches"`
	TranscriptMatches   int  `json:"transcript_matches"`
	DataMatches         int  `json:"data_matches"`
	ExpiryMatches       int  `json:"expiry_matches"`
	ContinuationMatches int  `json:"continuation_matches"`
}

func feed(acc *openai.ChatCompletionAccumulator, index int, delta map[string]any, finish string) {
	row := map[string]any{"index": index, "delta": delta}
	if finish != "" {
		row["finish_reason"] = finish
	}
	wire, _ := json.Marshal(map[string]any{"id": "fixture", "object": "chat.completion.chunk", "created": 1, "model": "fixture-audio", "choices": []any{row}})
	var chunk openai.ChatCompletionChunk
	if err := json.Unmarshal(wire, &chunk); err != nil {
		panic(err)
	}
	if !acc.AddChunk(chunk) {
		panic("chunk rejected")
	}
}
func run(cut int, interleaved, late bool) Check {
	var acc openai.ChatCompletionAccumulator
	n := 1
	if interleaved {
		n = 2
	}
	data := []string{"AQIDBAUGBwgJ", "CQgHBgUEAwIB"}
	for i := 0; i < n; i++ {
		feed(&acc, i, map[string]any{"role": "assistant", "audio": map[string]any{"id": fmt.Sprintf("fictional-audio-%d", i), "transcript": fmt.Sprintf("part%d:", i), "data": data[i][:cut]}}, "")
	}
	for i := n - 1; i >= 0; i-- {
		feed(&acc, i, map[string]any{"audio": map[string]any{"transcript": "done", "data": data[i][cut:]}}, "")
	}
	for i := 0; i < n; i++ {
		if late {
			feed(&acc, i, map[string]any{}, "stop")
			feed(&acc, i, map[string]any{"audio": map[string]any{"expires_at": 1700000100 + i}}, "")
		} else {
			feed(&acc, i, map[string]any{"audio": map[string]any{"expires_at": 1700000100 + i}}, "stop")
		}
	}
	result := Check{Cut: cut, Interleaved: interleaved, LateExpiry: late, Choices: len(acc.Choices)}
	if len(acc.Choices) != n {
		panic("choice count mismatch")
	}
	for i, c := range acc.Choices {
		expectedID := fmt.Sprintf("fictional-audio-%d", i)
		if c.FinishReason == "stop" {
			result.TerminalMatches++
		}
		if c.Message.Audio.ID == expectedID {
			result.IDMatches++
		}
		if c.Message.Audio.Transcript == fmt.Sprintf("part%d:done", i) {
			result.TranscriptMatches++
		}
		if c.Message.Audio.Data == data[i] {
			result.DataMatches++
		}
		if c.Message.Audio.ExpiresAt == int64(1700000100+i) {
			result.ExpiryMatches++
		}
		param := c.Message.ToParam()
		if param.OfAssistant != nil && param.OfAssistant.Audio.ID == expectedID {
			result.ContinuationMatches++
		}
	}
	return result
}
func main() {
	checks := []Check{}
	for cut := 1; cut < 12; cut++ {
		for _, interleaved := range []bool{false, true} {
			for _, late := range []bool{false, true} {
				checks = append(checks, run(cut, interleaved, late))
			}
		}
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	if err := enc.Encode(checks); err != nil {
		panic(err)
	}
}
