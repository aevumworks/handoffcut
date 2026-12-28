// Compare independent buffered-response reader evidence and SDK settlement.
// A complete body is not proof of business completion or permission to retry.
export function reviewBufferedBody(expectedDigest,evidence){
  if(typeof expectedDigest!=="string"||!/^[0-9a-f]{64}$/.test(expectedDigest)||
     !evidence||!["complete","failed"].includes(evidence.reader)||
     typeof evidence.transportAborted!=="boolean"||
     !["returned","rejected"].includes(evidence.sdk)||
     (evidence.reader==="complete"?typeof evidence.digest!=="string"||!/^[0-9a-f]{64}$/.test(evidence.digest):evidence.digest!==null))
    throw new TypeError("invalid independent reader evidence");
  const exact=evidence.reader==="complete"&&evidence.digest===expectedDigest;
  return {sdk_returned:evidence.sdk==="returned",reader_complete:evidence.reader==="complete",
    approved_body_matched:exact,transport_aborted:evidence.transportAborted,
    settlement:exact?(evidence.sdk==="returned"?"body-and-sdk-match":"body-matches-sdk-rejected"):
      (evidence.reader==="failed"?"reader-failed":"body-differs"),
    business_completion_verified:false,retry_authorized:false};
}
