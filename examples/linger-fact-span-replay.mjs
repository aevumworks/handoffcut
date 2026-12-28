import { createHash } from 'node:crypto';
import { readFileSync, mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { reviewFactSpan, sha256Text } from '../fact-span-receipt.mjs';

const [indexPath, bm25Path] = process.argv.slice(2);
if (!indexPath || !bm25Path) throw new Error('Provide exact public source files');
const source = readFileSync(indexPath, 'utf8');
const bm25 = readFileSync(bm25Path, 'utf8');
const hash = (x) => createHash('sha256').update(x).digest('hex');
const pins = {index: 'c522cca7ad4389364d2be190083dcf47590aae0f54e0f1afcef70c94e2afbcc7',
              bm25: 'a86c754702dbf6e03173c315cb7ef16a95febb1a4ffe839b194a0eb9bee116ce'};
if (hash(source) !== pins.index || hash(bm25) !== pins.bm25) throw new Error('Source pin mismatch');
function slice(start, end) {
  const a = source.indexOf(start), b = source.indexOf(end, a);
  if (a < 0 || b <= a) throw new Error('Missing exact source boundary');
  return source.slice(a, b);
}
const d = mkdtempSync(join(tmpdir(), 'fact-span-native-'));
try {
  writeFileSync(join(d, 'bm25.mts'), bm25);
  writeFileSync(join(d, 'actual.mts'),
    'import { tokenizeSearchText } from "./bm25.mts";\n' +
    slice('const ROOM_HEADER =', '/** The contract') +
    slice('export function factChunk(', '/**\n * A fact happened') +
    slice('export function messageAt(', '/**\n * Extracts Session facts') +
    '\nexport { contentStart };\n');
  const {factChunk, messageAt, contentStart} = await import(pathToFileURL(join(d, 'actual.mts')));
  const time1 = '2026-01-01T01:00:00Z', time2 = '2026-01-01T07:00:00Z';
  const head = (name, time) => '## ' + time + ' · ' + name + '\n\n';
  const h1 = head('A',time1), h2 = head('B',time2);
  const rows = [];
  function run(id, text1, text2, quote, {which=2, separate=false, sameOwner=false, attachment=false}={}) {
    const first = h1 + text1 + '\n\n';
    const secondHeading = sameOwner ? h1 : h2;
    const second = secondHeading + (attachment ? '### Attachment: invented.txt\n\n' : '') + text2;
    const raw = first + second;
    const chunks = separate ? [{id:'one', start:0, content:first}, {id:'two', start:first.length, content:second}] :
      [{id:'whole', start:0, content:raw}];
    const selected = factChunk({what:quote, entities:[]}, chunks);
    const observed = messageAt(raw, contentStart(selected));
    const start = which === 1 ? raw.indexOf(quote) : raw.indexOf(quote, first.length);
    if (start < 0) throw new Error('Expected fixture quote missing');
    const approval = {sourceSha256:sha256Text(raw), start, end:start+quote.length,
      spanSha256:sha256Text(quote), speaker:which===1||sameOwner?'A':attachment?null:'B',
      mentionedAt:which===1||sameOwner?time1:time2};
    const receipt = reviewFactSpan(raw, approval, observed);
    const anchored = reviewFactSpan(raw, approval, {...observed, sourceSha256:approval.sourceSha256,
      start:approval.start, end:approval.end});
    const exact = reviewFactSpan(raw, approval, {...approval});
    rows.push({id,selected:selected.id,expected:{speaker:approval.speaker,mentionedAt:approval.mentionedAt},
      observed,projectionMatches:receipt.projectionMatches,unanchoredPass:receipt.matched,
      correctSpanWithObservedMetadata:anchored.matched,exactControl:exact.matched});
  }
  run('first-fact','Alpha apple','Beta orange','Alpha apple',{which:1});
  run('later-fact','Alpha apple','Beta orange','Beta orange');
  run('later-separate','Alpha apple','Beta orange','Beta orange',{separate:true});
  run('later-cjk-emoji','😀 初始说明','第二条 建筑图纸','建筑图纸');
  run('repeat-different-owner','Same statement','Same statement','Same statement');
  run('repeat-same-owner','Same statement','Same statement','Same statement',{sameOwner:true});
  run('attachment-in-shared-chunk','Greeting','Invented attachment claim','Invented attachment claim',{attachment:true});
  run('first-separate','Alpha apple','Beta orange','Alpha apple',{which:1,separate:true});
  if (rows.length !== 8 || rows.some(r=>!r.exactControl||r.unanchoredPass)) throw new Error('Control failure');
  console.log(JSON.stringify({pins,sourceCommit:'d4a41984ce984932e767746e417cb43b219ecc14',
    scope:'actual helper code, invented chunks; no database or model',
    rows,projectionPass:rows.filter(r=>r.projectionMatches).length},null,2));
} finally {rmSync(d,{recursive:true,force:true});}
