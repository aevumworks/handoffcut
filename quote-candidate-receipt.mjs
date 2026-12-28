// Advisory text-only quote evidence: never establishes remote identity.
export function quoteCandidates(needle, messages) {
  if (typeof needle !== "string" || needle.length > 50000 ||
      !Array.isArray(messages) || messages.length > 1000) {
    throw new TypeError("bounded normalized quote window required");
  }
  const seen = new Set();
  const matches = [];
  for (const row of messages) {
    if (!row || typeof row.id !== "string" || !row.id.length || row.id.length > 256 ||
        seen.has(row.id) || typeof row.body !== "string" || row.body.length > 50000 ||
        !Array.isArray(row.attachments) || row.attachments.length > 100 ||
        row.attachments.some(name => typeof name !== "string" || name.length > 1024)) {
      throw new TypeError("invalid normalized candidate");
    }
    seen.add(row.id);
    if (!needle) continue;
    const exact = row.body === needle || row.attachments.includes(needle);
    const partial = !!row.body && (row.body.includes(needle) ||
      (row.body.length >= 4 && needle.includes(row.body)));
    if (exact || partial) {
      matches.push({ id: row.id, kind: exact ? "exact" : "partial" });
    }
  }
  return {
    status: matches.length === 0 ? "no_candidate" :
      matches.length === 1 ? "unique_in_window" : "ambiguous",
    candidates: matches,
    // Even a unique matching candidate is NOT a native external-ref binding.
    identity_verified: false,
    attachment_authorized: false,
  };
}
