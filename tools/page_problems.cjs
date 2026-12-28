// SPDX-License-Identifier: Apache-2.0
// What the analysis page puts under "Problems", before and after the rule that a distribution shift the references show
// among themselves is a change to review (saWithin in apps/local/sensor.js). Same files, same server answers; only the
// place of the card differs. The files come from tools/page_windows.py.
//
//   node tools/page_problems.cjs <windows.json> [part/parts] > cases.json
//   node tools/page_problems.cjs --markdown cases.json ...
//
// For every file: the sensors with a problem card without the rule (before) and with it (after), and with any card at all
// (cards). A healthy file is right when it has no problem. A fault is ``flagged`` when the file has a problem card;
// where the faulty sensor is known it is ``found`` when that sensor has one, and ``exact`` when no other sensor has.
//
// ``unfit`` counts the files the page called consistent although two or more sensors no longer fit together (saTwinUnclear).
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765 (or AEGIS_BASE) with its own state folder; parts can run
// beside each other, each with its own server. Nothing is written to the history.
'use strict';
const fs=require('fs'),path=require('path');
const S=require(path.join(__dirname,'..','apps','local','sensor.js'));
const {wilson}=require(path.join(__dirname,'fault_size_curve.cjs'));
const BASE=process.env.AEGIS_BASE||'http://127.0.0.1:8765';

const named=(m,all)=>[...new Set([...m.findings,...m.inFile].filter(c=>all||!S.saIsChange(c)).map(c=>c.observation?.column??c.column??''))].sort();
async function main(src,part,parts){
 const {token}=await (await fetch(BASE+'/api/session',{headers:{'Sec-Fetch-Site':'same-origin'}})).json(),auth={Origin:BASE,Authorization:'Bearer '+token};
 const post=async(p,body,type='application/json',extra={})=>{const r=await fetch(BASE+p,{method:'POST',headers:{...auth,'Content-Type':type,...extra},body}),j=await r.json();
  if(!r.ok)throw new Error(p+' '+r.status+' '+JSON.stringify(j));return j;};
 const b64=x=>Buffer.from(x).toString('base64'),profile=x=>post('/api/profile',x,'text/csv',{'X-Sensitivity':'normal'}),out=[];
 let key=null,rates=null;
 const items=JSON.parse(fs.readFileSync(src,'utf8')),cases=[...new Set(items.map(i=>i.set+'|'+i.case))];
 for(const item of items){
  if(cases.indexOf(item.set+'|'+item.case)%parts!==part)continue;
  const references_b64=item.refs.map(b64),csv_b64=b64(item.file),body=JSON.stringify({name:'_analysis',csv_b64});
  if(key!==item.set+'|'+item.case){
   await post('/api/baselines/save',JSON.stringify({name:'_analysis',references_b64,analysis:true}));
   rates=S.saRefRates(await Promise.all(item.refs.map(profile)));key=item.set+'|'+item.case;
  }
  const [comparison,inv,own,inside]=await Promise.all([post('/api/baselines/compare',body),post('/api/baselines/investigate',body),profile(item.file),
   post('/api/baselines/segments',JSON.stringify({name:'_analysis',csv_b64,references_b64}))]);
  const r={...inside,model:S.saModel(comparison,inv.investigation,own,[],rates)},before=named(r.model),cards=named(r.model,true);
  out.push({set:item.set,case:item.case,kind:item.kind,sensors:item.sensors,before,after:named(S.saWithin(r).model),cards,
   quiet:!cards.length&&!S.saSegmentOnlyColumns(r,r.model).length&&!r.twin?.isolated,unfit:S.saTwinUnclear(r,r.model,S.saSegmentOnlyColumns(r,r.model))});
 }
 return out;
}

const show=(k,n)=>{const [lo,hi]=wilson(k,n).map(x=>Math.round(100*x));return `${k}/${n} (${lo}–${hi}%)`;};
function summarise(cases){
 const out=[];
 for(const set of [...new Set(cases.map(c=>c.set))]){
  const mine=cases.filter(c=>c.set===set),rate=(list,f)=>({hits:list.filter(f).length,n:list.length});
  const faults=mine.filter(c=>!['healthy','process'].includes(c.kind)),known=faults.filter(c=>c.sensors.length);
  for(const when of ['cards','before','after'])out.push({set,when,healthy:rate(mine.filter(c=>c.kind==='healthy'),c=>c[when].length),
   process:rate(mine.filter(c=>c.kind==='process'),c=>c[when].length),flagged:rate(faults,c=>c[when].length),
   found:rate(known,c=>c.sensors.some(s=>c[when].includes(s))),exact:rate(known,c=>c[when].length>0&&c[when].every(s=>c.sensors.includes(s))&&c.sensors.every(s=>c[when].includes(s)))});
 }
 return out;
}
function markdown(cases){
 const words={cards:'any card',before:'problems, before',after:'problems, with the rule'},cell=x=>x.n?show(x.hits,x.n):'–';
 return ['| Files | Counted | Healthy files flagged | Process changes flagged | Fault files flagged | Faulty sensor found | Only the faulty sensor |','|---|---|---|---|---|---|---|',
  ...summarise(cases).map(r=>`| ${r.set} | ${words[r.when]} | ${['healthy','process','flagged','found','exact'].map(k=>cell(r[k])).join(' | ')} |`)].join('\n');
}

// Files without any card, change point or odd sensor, and those of them that now carry the change "no longer fit together".
function unfit(cases){
 return ['| Files | Healthy | Process change | Fault |','|---|---|---|---|',...[...new Set(cases.map(c=>c.set))].map(set=>{
  const cell=f=>{const mine=cases.filter(c=>c.set===set&&c.quiet&&f(c.kind));return `${mine.filter(c=>c.unfit.length).length} of ${mine.length}`;};
  return `| ${set} | ${cell(k=>k==='healthy')} | ${cell(k=>k==='process')} | ${cell(k=>!['healthy','process'].includes(k))} |`;})].join('\n');
}

module.exports={named,summarise,markdown,unfit};
if(require.main===module){
 const [a,...rest]=process.argv.slice(2);
 if(a==='--markdown'&&rest.length){const all=rest.flatMap(f=>JSON.parse(fs.readFileSync(f,'utf8')));console.log(markdown(all)+'\n\n'+unfit(all));}
 else if(!a){console.error('usage: node tools/page_problems.cjs <windows.json> [part/parts]');process.exit(2);}
 else{const [part,parts]=(rest[0]||'0/1').split('/').map(Number);
  main(a,part,parts).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e.message);process.exit(1);});}
}
