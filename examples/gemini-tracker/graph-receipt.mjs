// Compare explicit final task-graph intent with an independent settled graph.
const statuses = new Set(['open','in_progress','blocked','closed']);
function roster(rows) {
  if (!Array.isArray(rows) || rows.length < 1 || rows.length > 4096) throw Error('invalid roster size');
  const out = new Map();
  let edges = 0;
  for (const row of rows) {
    if (!row || typeof row.id !== 'string' || !row.id || row.id.length > 128 ||
        !statuses.has(row.status) || !Array.isArray(row.dependencies) ||
        row.dependencies.some(d => typeof d !== 'string' || !d || d.length > 128) ||
        new Set(row.dependencies).size !== row.dependencies.length ||
        out.has(row.id)) throw Error('invalid task identity, status or dependencies');
    edges += row.dependencies.length;
    if (edges > 65536) throw Error('edge budget');
    out.set(row.id, {status:row.status, dependencies:[...row.dependencies].sort()});
  }
  return out;
}
function invariants(graph) {
  const indegree = new Map([...graph].map(([id])=>[id,0]));
  const consumers = new Map([...graph].map(([id])=>[id,[]]));
  let missingEdges=0, closedOpenEdges=0;
  for (const [id,row] of graph) for (const dep of row.dependencies) {
    if (!graph.has(dep)) { missingEdges++; continue; }
    if (row.status==='closed' && graph.get(dep).status!=='closed') closedOpenEdges++;
    indegree.set(id,indegree.get(id)+1);
    consumers.get(dep).push(id);
  }
  const queue=[...indegree].filter(([,n])=>n===0).map(([id])=>id);
  for (let i=0;i<queue.length;i++) for (const dependent of consumers.get(queue[i])) {
    indegree.set(dependent,indegree.get(dependent)-1);
    if (indegree.get(dependent)===0) queue.push(dependent);
  }
  // Remaining includes nodes blocked downstream of a cycle, not just cycle members.
  return {missingEdges,closedOpenEdges,cycleBlockedTasks:graph.size-queue.length};
}
export function graphReceipt(expectedRows, observedRows) {
  const expected=roster(expectedRows), actual=roster(observedRows);
  if (Object.values(invariants(expected)).some(Boolean)) throw Error('invalid approved graph');
  let missingTasks=0, extraTasks=0, statusChanges=0, dependencyChanges=0;
  for (const [id,row] of expected) {
    const observed=actual.get(id);
    if (!observed) {missingTasks++;continue;}
    if(row.status!==observed.status) statusChanges++;
    if(JSON.stringify(row.dependencies)!==JSON.stringify(observed.dependencies)) dependencyChanges++;
  }
  for (const id of actual.keys()) if(!expected.has(id)) extraTasks++;
  const result={missingTasks,extraTasks,statusChanges,dependencyChanges,...invariants(actual)};
  return {...result,matched:!Object.values(result).some(Boolean)};
}
