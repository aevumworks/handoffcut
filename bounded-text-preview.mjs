// Explicit prefix preview, not a silent repair or full-output substitute.
import {createHash} from "node:crypto";
const MAX_UNITS = 262144;
const MAX_BYTES = 4 * MAX_UNITS;
const hash = text => createHash("sha256").update(text, "utf8").digest("hex");

function validate(text) {
  if (typeof text !== "string" || text.length > MAX_UNITS) throw new RangeError("bounded text required");
  for (const scalar of text) {
    const cp = scalar.codePointAt(0);
    if (cp >= 0xd800 && cp <= 0xdfff) throw new TypeError("invalid Unicode scalar text");
  }
}

function normalizedBudget(budget) {
  if (budget === null || typeof budget !== "object" || Array.isArray(budget)
      || Object.keys(budget).sort().join(",") !== "maxUtf16,maxUtf8"
      || !Number.isInteger(budget.maxUtf16) || !Number.isInteger(budget.maxUtf8)
      || budget.maxUtf16 < 0 || budget.maxUtf16 > MAX_UNITS
      || budget.maxUtf8 < 0 || budget.maxUtf8 > MAX_BYTES) throw new RangeError("explicit bounded encoding limits required");
  return {maxUtf16: budget.maxUtf16, maxUtf8: budget.maxUtf8};
}

export function boundedTextPreview(text, budget) {
  validate(text);
  const limits = normalizedBudget(budget);
  const segmenter = new Intl.Segmenter("und", {granularity: "grapheme"});
  let end = 0, bytes = 0;
  for (const {segment} of segmenter.segment(text)) {
    const nextBytes = Buffer.byteLength(segment, "utf8");
    if (end + segment.length > limits.maxUtf16 || bytes + nextBytes > limits.maxUtf8) break;
    end += segment.length;
    bytes += nextBytes;
  }
  const preview = text.slice(0, end);
  return {preview, truncated: end !== text.length, budget: limits,
    sourceUtf16: text.length, sourceUtf8: Buffer.byteLength(text, "utf8"),
    previewUtf16: end, previewUtf8: bytes,
    sourceSha256: hash(text), previewSha256: hash(preview),
    scope: "explicit_runtime_grapheme_prefix", unicodeRuntime: process.versions.unicode ?? null};
}

// Independent source identity must be pinned outside the delivery path.
// This is a prefix contract only, not full-text delivery or authorization.
export function reviewTextPreview(source, received, budget, requiredSourceSha256) {
  validate(received);
  const expected = boundedTextPreview(source, budget);
  if (requiredSourceSha256 !== expected.sourceSha256) throw new Error("source identity mismatch");
  return {matched: received === expected.preview, expectedTruncated: expected.truncated,
    expectedUtf16: expected.previewUtf16, expectedUtf8: expected.previewUtf8,
    receivedUtf16: received.length, receivedUtf8: Buffer.byteLength(received, "utf8"),
    sourceSha256: expected.sourceSha256, expectedPreviewSha256: expected.previewSha256,
    receivedPreviewSha256: hash(received), unicodeRuntime: expected.unicodeRuntime,
    scope: expected.scope, fullTextDelivered: received === source};
}
