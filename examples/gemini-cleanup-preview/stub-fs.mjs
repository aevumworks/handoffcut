import {state} from "./stub-state.mjs";import path from "node:path";
const root=path.join("/fixture","tool-outputs"),chats=path.join("/fixture","chats");
function tool(p){if(path.dirname(p)!==root)throw Error("unexpected synthetic path");return path.basename(p);}
export async function access(p){if(p!==root)throw Error("unexpected access");}
export async function readdir(p,opts){if(p!==root||!opts?.withFileTypes)throw Error("unexpected list");return state.entries.map(e=>({name:e.name,isFile:()=>e.kind==="file",isDirectory:()=>e.kind==="directory"}));}
export async function stat(p){const name=tool(p),e=state.entries.find(e=>e.name===name);if(!e)throw Error("unexpected stat");return {mtime:new Date(state.now-e.age*3600000)};}
export async function unlink(p){if(path.dirname(p)===chats){if(!state.sessions.some(e=>e.fileName===path.basename(p)))throw Error("unexpected session");state.actions.push(["session",path.basename(p)]);}else state.actions.push(["file",tool(p)]);}
export async function rm(p,opts){if(!opts?.recursive||!opts?.force)throw Error("unexpected rm");state.actions.push(["directory",tool(p)]);}
export async function open(){throw Error("read not permitted")}
export async function readFile(){throw Error("read not permitted")}
