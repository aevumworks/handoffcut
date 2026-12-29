export let state;
export function reset(){const now=Date.now();state={now,actions:[],warnings:[],entries:[
  {name:"new.txt",kind:"file",age:0.5},
  {name:"older.txt",kind:"file",age:2},
  {name:"old.txt",kind:"file",age:120},
  {name:"session-old",kind:"directory",age:120},
  {name:"session-recent",kind:"directory",age:0.5},
],sessions:[
  {fileName:"session-current.json",sessionInfo:{id:"current",lastUpdated:new Date(now-1800000).toISOString(),isCurrentSession:true}},
  {fileName:"session-older.json",sessionInfo:{id:"older",lastUpdated:new Date(now-7200000).toISOString(),isCurrentSession:false}},
  {fileName:"session-old.json",sessionInfo:{id:"old",lastUpdated:new Date(now-432000000).toISOString(),isCurrentSession:false}},
]};}
