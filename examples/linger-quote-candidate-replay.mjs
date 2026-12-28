import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { quoteCandidates } from "../quote-candidate-receipt.mjs";

const source = process.argv[2];
const sha = createHash("sha256").update(await readFile(source)).digest("hex");
if (sha !== "0c7a73c9e193f2225062393c83575c321c638c40abdab349210fa368de5e594b")
  throw Error("unexpected Linger channel bridge source");
const { matchQuotedRoomMessage, channelPlainText } = await import(pathToFileURL(source).href);
const c = (id,rawMessage,attachmentFilenames=[]) => ({id,rawMessage,attachmentFilenames});
const rows = [
  {name:"unique_exact",quote:"Ready",truth:"a",messages:[c("a","Ready"),c("b","Later")]},
  {name:"exact_duplicate",quote:"Ready",truth:"a",messages:[c("a","Ready"),c("b","Ready")]},
  {name:"normalized_markdown",quote:"Ready",truth:"a",messages:[c("a","## Ready"),c("b","**Ready**")]},
  {name:"distinct_url_same_label",quote:"See report",truth:"a",messages:[c("a","[See report](https://example.invalid/a)"),c("b","[See report](https://example.invalid/b)")]},
  {name:"attachment_text_collision",quote:"report.pdf",truth:"a",messages:[c("a","Attached",["report.pdf"]),c("b","report.pdf")]},
  {name:"two_partial",quote:"batch complete",truth:"a",messages:[c("a","old batch complete today"),c("b","new batch complete tomorrow")]},
  {name:"exact_partial_conflict",quote:"batch complete",truth:"a",messages:[c("a","old batch complete today"),c("b","batch complete")]},
  {name:"reverse_containment",quote:"invoice is ready",truth:"a",messages:[c("a","invoice is ready"),c("b","ready")]},
  {name:"unique_partial",quote:"batch complete",truth:"a",messages:[c("a","old batch complete today"),c("b","different")]},
  {name:"no_candidate",quote:"missing",truth:null,messages:[c("a","ready")]},
  {name:"blank",quote:"  ",truth:null,messages:[c("a","ready")]},
  // Deliberately prove that visible uniqueness is NOT actual identity:
  // the intended old source is not in this observed window.
  {name:"outside_window",quote:"Ready",truth:"unobserved",messages:[c("b","Ready")]},
];
const normal = value => channelPlainText(value,{includeLinkUrls:false}).replace(/\s+/g," ").trim();
const results=rows.map(row=>{
  const actual=matchQuotedRoomMessage(row.messages,row.quote)??null;
  const advisory=quoteCandidates(normal(row.quote),row.messages.map(m=>({id:m.id,body:normal(m.rawMessage),attachments:m.attachmentFilenames.map(n=>n.trim()).filter(Boolean)})));
  if(advisory.identity_verified||advisory.attachment_authorized)throw Error("identity overclaim");
  return {case:row.name,actual,truth:row.truth,actual_correct:actual===row.truth,
    advisory:advisory.status,candidate_count:advisory.candidates.length,
    visible_unique_matches_truth:advisory.status==="unique_in_window"?advisory.candidates[0].id===row.truth:null};
});
if(results.filter(r=>!r.actual_correct).length!==7 || results.filter(r=>r.advisory==="ambiguous").length!==7) {
  throw Error(JSON.stringify(results));
}
console.log(JSON.stringify({source_sha256:sha,cases:results,
  wrong_actual:results.filter(r=>!r.actual_correct).length,
  ambiguous:results.filter(r=>r.advisory==="ambiguous").length},null,2));
