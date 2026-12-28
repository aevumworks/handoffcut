// Offline exact SDK encoding followed by standard-library multipart receiver.
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"mime"
	"mime/multipart"
	"os"
	"reflect"
	"runtime/debug"

	openai "github.com/openai/openai-go/v4"
)

type observed struct {
	Fields map[string][]string `json:"fields"`
	Files  map[string][]string `json:"files"`
}

func digest(b []byte) string { h := sha256.Sum256(b); return hex.EncodeToString(h[:]) }
func receive(body []byte, typ string) observed {
	_, params, err := mime.ParseMediaType(typ)
	if err != nil {
		panic(err)
	}
	r := multipart.NewReader(bytes.NewReader(body), params["boundary"])
	o := observed{map[string][]string{}, map[string][]string{}}
	for {
		p, err := r.NextPart()
		if err == io.EOF {
			break
		}
		if err != nil {
			panic(err)
		}
		raw, err := io.ReadAll(p)
		if err != nil {
			panic(err)
		}
		if p.FileName() != "" {
			o.Files[p.FormName()] = append(o.Files[p.FormName()], digest(raw))
		} else {
			o.Fields[p.FormName()] = append(o.Fields[p.FormName()], string(raw))
		}
	}
	return o
}
func encode(stream bool, model string, extras map[string]any) observed {
	p := openai.AudioTranscriptionNewParams{Model: openai.AudioModel(model), File: bytes.NewReader([]byte("synthetic fixture bytes"))}
	p.SetExtraFields(extras)
	if !stream {
		b, t, e := p.MarshalMultipart()
		if e != nil {
			panic(e)
		}
		return receive(b, t)
	}
	var b bytes.Buffer
	w := multipart.NewWriter(&b)
	if e := p.MarshalMultipartTo(w); e != nil {
		panic(e)
	}
	if e := w.Close(); e != nil {
		panic(e)
	}
	return receive(b.Bytes(), w.FormDataContentType())
}
func main() {
	info, ok := debug.ReadBuildInfo()
	if !ok {
		panic("build info")
	}
	v := ""
	for _, dep := range info.Deps {
		if dep.Path == "github.com/openai/openai-go/v4" {
			v = dep.Version
		}
	}
	if v != "v4.16.1" {
		panic("SDK pin " + v)
	}
	files := map[string][]string{"file": {digest([]byte("synthetic fixture bytes"))}}
	cases := []map[string]any{}
	for _, stream := range []bool{false, true} {
		name := "buffered"
		if stream {
			name = "writer"
		}
		type trial struct {
			label, model string
			extras       map[string]any
			expected     map[string][]string
		}
		trials := []trial{
			{"numeric_only", "whisper-1", map[string]any{"n": 3}, map[string][]string{"model": {"whisper-1"}, "n": {"3"}}},
			{"bool_only", "whisper-1", map[string]any{"flag": true}, map[string][]string{"model": {"whisper-1"}, "flag": {"true"}}},
			{"model_override_extra", "whisper-1", map[string]any{"model": "my-model"}, map[string][]string{"model": {"my-model"}}},
			{"explicit_string_extra", "whisper-1", map[string]any{"n": "3", "flag": "true"}, map[string][]string{"model": {"whisper-1"}, "n": {"3"}, "flag": {"true"}}},
			{"explicit_known_field", "my-model", map[string]any{"n": "3"}, map[string][]string{"model": {"my-model"}, "n": {"3"}}},
		}
		for _, t := range trials {
			o := encode(stream, t.model, t.extras)
			if !reflect.DeepEqual(o.Files, files) {
				panic(fmt.Sprint(o))
			}
			cases = append(cases, map[string]any{"path": name, "case": t.label, "expected_fields": t.expected, "captured": o, "matched": reflect.DeepEqual(o.Fields, t.expected)})
		}
		// Random map iteration can vary; do not pin the frequency. Every one
		// of these 256 mixed-type encodings must be missing numeric/bool fields.
		shapes := map[string]bool{}
		for i := 0; i < 256; i++ {
			o := encode(stream, "whisper-1", map[string]any{"a": "x", "b": "y", "n": 3, "flag": true})
			if len(o.Fields["n"]) > 0 || len(o.Fields["flag"]) > 0 || !reflect.DeepEqual(o.Files, files) {
				panic("mixed case changed")
			}
			key := ""
			if len(o.Fields["a"]) > 0 {
				key += "a"
			}
			if len(o.Fields["b"]) > 0 {
				key += "b"
			}
			shapes[key] = true
		}
		cases = append(cases, map[string]any{"path": name, "case": "mixed_256", "all_missing_nonstring": true, "attempts": 256, "exact_files": true, "variation_observed": len(shapes) > 1})
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	if e := enc.Encode(map[string]any{"sdk": v, "external_api_called": false, "cases": cases}); e != nil {
		panic(e)
	}
}
