import { createHash } from 'node:crypto';

export const sha256Text = (s) => createHash('sha256').update(s, 'utf8').digest('hex');
const sameText = (x, y) => x === y;
const hex = (x) => typeof x === 'string' && /^[0-9a-f]{64}$/.test(x);
function range(s, start, end) {
  const boundary = (i) => !(i > 0 && i < s.length &&
    /[\uD800-\uDBFF]/.test(s[i - 1]) && /[\uDC00-\uDFFF]/.test(s[i]));
  return Number.isSafeInteger(start) && Number.isSafeInteger(end) &&
    0 <= start && start < end && end <= s.length && boundary(start) && boundary(end);
}
function metadata(x) {
  return x && (x.speaker === null || typeof x.speaker === 'string') &&
    typeof x.mentionedAt === 'string' && Number.isFinite(Date.parse(x.mentionedAt));
}

/** Exact approved source slice and metadata projection; no inferred attribution. */
export function reviewFactSpan(source, approval, observed) {
  if (typeof source !== 'string' || source.length > 2_000_000 || !source.isWellFormed() ||
      !approval || !metadata(approval) || !hex(approval.sourceSha256) ||
      !hex(approval.spanSha256) || !range(source, approval.start, approval.end)) {
    throw new TypeError('Invalid approved source span');
  }
  if (!sameText(approval.sourceSha256, sha256Text(source)) ||
      !sameText(approval.spanSha256, sha256Text(source.slice(approval.start, approval.end)))) {
    throw new TypeError('Approved source/span digest does not match');
  }
  if (!metadata(observed)) throw new TypeError('Missing observed attribution metadata');
  const supplied = observed.start !== undefined || observed.end !== undefined || observed.sourceSha256 !== undefined;
  if (supplied && (!hex(observed.sourceSha256) || !range(source, observed.start, observed.end))) {
    throw new TypeError('Malformed observed source anchor');
  }
  const projectionMatches = observed.speaker === approval.speaker &&
    observed.mentionedAt === approval.mentionedAt;
  const anchorMatches = supplied && observed.sourceSha256 === approval.sourceSha256 &&
    observed.start === approval.start && observed.end === approval.end;
  return {projectionMatches, anchorMatches, matched: projectionMatches && anchorMatches,
    anchorStatus: !supplied ? 'missing' : anchorMatches ? 'exact' : 'different'};
}
