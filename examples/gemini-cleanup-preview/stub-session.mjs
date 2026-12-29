import {state} from "./stub-state.mjs";
export async function getAllSessionFiles(dir,id){if(id!=="current")throw Error("unexpected session");return structuredClone(state.sessions);}
