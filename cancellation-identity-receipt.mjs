// Classify cancellation within a trusted local adapter boundary, never grant retry.
export function observeCancellation(error, {signal,knownAbortClasses,coverageComplete,dispatchCount}){
  let known=false,causeMatches=false,aborted=false;
  if(!Array.isArray(knownAbortClasses)||knownAbortClasses.length<1||knownAbortClasses.length>16||
    !knownAbortClasses.every(c=>typeof c==="function")||typeof coverageComplete!=="boolean"||
    !Number.isSafeInteger(dispatchCount)||dispatchCount<0)throw Error("invalid captured context");
  try{
    aborted=signal instanceof AbortSignal&&signal.aborted;
    known=knownAbortClasses.some(c=>error instanceof c);
    const d=Object.getOwnPropertyDescriptor(error,"cause");
    causeMatches=aborted&&!!d&&Object.hasOwn(d,"value")&&Object.is(d.value,signal.reason);
  }catch{known=false;causeMatches=false;}
  const correlated=known&&causeMatches;
  return {kind:!correlated?"unclassified":!coverageComplete?"capture_incomplete":dispatchCount===0?"observed_pre_dispatch_cancel":"cancel_with_dispatch_observed",
    known_abort_class:known,exact_signal_cause:causeMatches,coverage_complete:coverageComplete,
    dispatch_count:dispatchCount,retry_authorized:false};
}
