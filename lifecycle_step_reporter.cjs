const fs=require('node:fs');
class Recorder {
 constructor(){this.results=Object.create(null);this.started=new Map();}
 onTestBegin(test,result){if(result.retry!==0||Object.hasOwn(this.results,test.title))throw Error('duplicate title or retry');this.results[test.title]=[];}
 onStepBegin(test,result,step){
  if(step.category!=='test.step')return;
  let path=[step.title];for(let p=step.parent;p;p=p.parent)if(p.category==='test.step')path.unshift(p.title);
  const rows=this.results[test.title]??=[];this.results[test.title]=rows;
  const row={path,complete:false};rows.push(row);this.started.set(step,row);
 }
 onStepEnd(test,result,step){if(this.started.has(step)){this.started.get(step).complete=true;this.started.delete(step);}}
 onEnd(){if(this.started.size)throw Error('incomplete step');fs.writeFileSync(process.env.LEDGER, JSON.stringify(this.results),{flag:'wx'});}
}
module.exports=Recorder;
