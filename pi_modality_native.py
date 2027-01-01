"""Compile two exact public Linger functions in a minimal isolated Go harness."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from pi_modality_receipt import review
CAP_PIN="7d5cfba88823823a9978ec630e0894bd0114c9bef9d2286bbe6b9ecbfbcaeb3b"
PROFILE_PIN="24cfb8c0c7a7c438bc489510078190e28b23598faf0eb97a09005ef737ebdfe9"

# Non-modality collaborators are inert minimal typed stand-ins, not Linger runtime.
HARNESS=r'''
package main
import ("encoding/json";"os";"fmt")
type piTokenPolicy int
func (p piTokenPolicy) resolve(w uint64,e *piModelEntry) uint64 {return 1}
const byokTokens piTokenPolicy=0
const defaultByokContextWindow uint64=4096
const savedChatTemplate="template"
const savedEffortOff="effort"
const piNativeJSONSchemaSupportedStreaming="stream"
const piNativeJSONSchemaSupportedBuffered="buffer"
const piNativeJSONSchemaLegacySupported="legacy"
var byokLevels=map[string]*string{}
type piModelCompat struct {ThinkingFormat string; SupportsReasoningEffort *bool}
type adapter struct {Levels map[string]*string;Compat *piModelCompat;CanDisable bool}
func standardPiAdapter(api,base string,levels map[string]*string,efforts []string) adapter {return adapter{Levels:map[string]*string{}}}
type ByokCredentials struct {ContextWindow uint64;SupportedEfforts []string;ModelID,Protocol,ThinkingControl,NativeJSONSchema string}
func(c *ByokCredentials) selector() string{return c.ModelID}
func(c *ByokCredentials) EffectiveConcurrency() uint64{return 1}
func sanitizeByokEfforts(v []string) []string{return v}
type PiCapabilities struct {PiModel string; tokens piTokenPolicy; Concurrency,ContextWindow uint64; Efforts []string; Vision,Reasoning,StreamingSchema,NativeSchema bool; Adapter adapter}
type piModelEntry struct {ID,Name string; Input []string; Reasoning bool; ContextWindow,MaxTokens uint64; ThinkingLevelMap map[string]*string; Compat *piModelCompat}
type outcome struct {Provider string `json:"provider"`; ID string `json:"id"`; Expected []string `json:"expected_input"`; Input []string `json:"input"`}
func main(){
 var out []outcome
 for _,protocol:=range []string{"openai-chat","openai-responses","other"}{
  for _,control:=range []string{"","template","effort"}{
   for _,vision:=range []bool{false,true}{
    id:=fmt.Sprintf("%s-%s-%t",protocol,control,vision)
    want:=[]string{"text"};if vision{want=append(want,"image")}
    c:=&ByokCredentials{ModelID:id,Protocol:protocol,ThinkingControl:control}
    actual:=c.piCapabilities("http://unused.invalid","fixture").profileEntry(id,id,nil)
    out=append(out,outcome{"byok",id,want,actual.Input})
    managed:=PiCapabilities{Vision:vision}.profileEntry(id,id,nil)
    out=append(out,outcome{"managed-control",id,want,managed.Input})
   }
  }
 }
 json.NewEncoder(os.Stdout).Encode(out)
}
'''

def extract(path,pin,signature):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("source pin mismatch")
    text=raw.decode("utf-8")
    m=re.search(r"(?m)^"+re.escape(signature)+r"[^\n]*\{\n[\s\S]*?^\}",text)
    if not m:raise ValueError("function unavailable")
    return m.group(0)

def replay(go,capabilities,profile):
    code=HARNESS+"\n"+extract(capabilities,CAP_PIN,"func (c *ByokCredentials) piCapabilities(")+"\n"+extract(profile,PROFILE_PIN,"func (caps PiCapabilities) profileEntry(")+"\n"
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"main.go";p.write_text(code)
        env={**os.environ,"GOCACHE":str(Path(d)/"cache"),"GOPROXY":"off","GOTOOLCHAIN":"local","GO111MODULE":"off"}
        result=subprocess.run([go,"run",str(p)],cwd=d,env=env,capture_output=True,text=True,timeout=120,check=True)
        cases=json.loads(result.stdout)
    approvals=[];config={"providers":{}}
    for r in cases:
        approvals.append({k:r[k] for k in ("provider","id","expected_input")})
        config["providers"].setdefault(r["provider"],{"models":[]})["models"].append({"id":r["id"],"input":r["input"]})
    report=review(approvals,config)
    return {"cases":len(cases),"mismatches":sum(not r["matched"] for r in report["models"]),"rows":report["models"]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("capabilities",type=Path);p.add_argument("profile",type=Path);p.add_argument("--go",required=True);a=p.parse_args()
    print(json.dumps(replay(a.go,a.capabilities,a.profile),sort_keys=True,indent=2))
