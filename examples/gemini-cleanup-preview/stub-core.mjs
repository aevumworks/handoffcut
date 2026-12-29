import {state} from "./stub-state.mjs";
export const debugLogger={warn:x=>state.warnings.push(String(x)),debug:x=>{}};
export const SESSION_FILE_PREFIX="session-",TOOL_OUTPUTS_DIR="tool-outputs";
export const sanitizeFilenamePart=x=>x;
export class Storage{constructor(){throw Error("storage use forbidden")}}
export async function deleteSessionArtifactsAsync(id){state.actions.push(["artifact",id]);}
export async function deleteSubagentSessionDirAndArtifactsAsync(id){state.actions.push(["subagent",id]);}
