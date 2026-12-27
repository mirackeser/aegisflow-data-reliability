// SPDX-License-Identifier: Apache-2.0
// The analysis page's challenge mode, run unattended: ROUNDS secret rounds drawn from one seed, each planted in the
// healthy example file exactly as the page does it (apps/local/challenge.js), analysed through the same endpoints
// as the page, and scored with the page's own scoring. Synthetic data with known labels only: this measures how the
// analysis does on the faults the challenge can plant, not precision on real data.
//
//   node tools/challenge_trial.cjs [seed] [rounds] [faults] > challenge.json
//   node tools/challenge_trial.cjs --markdown < challenge.json
//
// faults is 1 (default), 2 (a second secret fault on another sensor) or same (the same fault on another sensor), as on
// the page. Runs before 2026-12-27 drew from 8 fault kinds, so their seeds now draw other rounds.
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765 (or AEGIS_BASE). Give the trial its own server and state
// folder: an analysis made in a browser on the same server replaces the shared baseline. Nothing is written to the
// history.
'use strict';
const fs=require('fs'),path=require('path');
const HERE=path.join(__dirname,'..','apps','local');
const S=require(path.join(HERE,'sensor.js')),C=require(path.join(HERE,'challenge.js'));
const BASE=process.env.AEGIS_BASE||'http://127.0.0.1:8765',VERSION='challenge-trial-v1',SEED=20261228,ROUNDS=120;
const QUESTIONS=['found','sensor','explained','start'];

async function client(){
 const {token}=await (await fetch(BASE+'/api/session',{headers:{'Sec-Fetch-Site':'same-origin'}})).json();
 const auth={Origin:BASE,Authorization:'Bearer '+token};
 const post=async(p,body,type='application/json',extra={})=>{const r=await fetch(BASE+p,{method:'POST',headers:{...auth,'Content-Type':type,...extra},body});
  const j=await r.json();if(!r.ok)throw new Error(p+' '+r.status+' '+JSON.stringify(j));return j;};
 const refText=fs.readFileSync(path.join(HERE,'examples','reference.csv')),refs=[refText.toString('base64')];
 await post('/api/baselines/save',JSON.stringify({name:'_analysis',references_b64:refs,analysis:true}));
 const refRates=S.saRefRates([await post('/api/profile',refText,'text/csv',{'X-Sensitivity':'normal'})]);
 return async text=>{
  const cur=Buffer.from(text),csv_b64=cur.toString('base64'),body=JSON.stringify({name:'_analysis',csv_b64,as_of:S.SA_AS_OF});
  const [comparison,inv,profile,seg]=await Promise.all([post('/api/baselines/compare',body),post('/api/baselines/investigate',body),
   post('/api/profile',cur,'text/csv',{'X-Sensitivity':'normal'}),
   post('/api/baselines/segments',JSON.stringify({name:'_analysis',csv_b64,references_b64:refs})).then(v=>v.segments,()=>null)]);
  return {model:S.saModel(comparison,inv.investigation,profile,[],refRates),segments:seg};
 };
}
const rate=(k,n)=>({k,n});
function summarise(rounds){
 const by={};
 for(const r of rounds){
  const row=by[r.truth.kind]||(by[r.truth.kind]={rounds:0,points:0,of:0,...Object.fromEntries(QUESTIONS.map(q=>[q,rate(0,0)])),others:0});
  row.rounds++;row.points+=r.score.points;row.of+=r.score.of;if(r.score.others.length)row.others++;
  for(const q of QUESTIONS){const v=r.score.items[q];if(v===null)continue;row[q].n++;if(v)row[q].k++;}
 }
 const all={rounds:rounds.length,points:0,of:0,others:0,...Object.fromEntries(QUESTIONS.map(q=>[q,rate(0,0)]))};
 for(const row of Object.values(by)){all.points+=row.points;all.of+=row.of;all.others+=row.others;for(const q of QUESTIONS){all[q].k+=row[q].k;all[q].n+=row[q].n;}}
 return {by,all};
}
// Two-fault rounds: every planted fault is counted under its own kind; "both found" and "no other sensor" per round.
const FAULT_QUESTIONS=['found','explained','start'];
function summarisePair(rounds){
 const by={},all={rounds:rounds.length,both:rate(0,rounds.length),sensor:rate(0,rounds.length),points:0,of:0,
  ...Object.fromEntries(FAULT_QUESTIONS.map(q=>[q,rate(0,0)]))};
 for(const r of rounds){
  all.points+=r.score.points;all.of+=r.score.of;if(r.score.items.found)all.both.k++;if(r.score.items.sensor)all.sensor.k++;
  r.truths.forEach((truth,i)=>{
   const row=by[truth.kind]||(by[truth.kind]={faults:0,...Object.fromEntries(FAULT_QUESTIONS.map(q=>[q,rate(0,0)]))});
   row.faults++;
   for(const q of FAULT_QUESTIONS){const v=r.score.faults[i].items[q];if(v===null)continue;row[q].n++;all[q].n++;if(v){row[q].k++;all[q].k++;}}
  });
 }
 return {by,all};
}
async function main(seed,rounds,faults=1){
 const base=fs.readFileSync(path.join(HERE,'examples','healthy.csv'),'utf8'),refT=C.chRows(fs.readFileSync(path.join(HERE,'examples','reference.csv'),'utf8'));
 const table=C.chRows(base),analyse=await client(),out=[];
 // the unmodified healthy file once: what the analysis names when nothing was planted
 const clean=C.chAnswer(await analyse(base));
 for(let i=0;i<rounds;i++){
  const truth=C.chChoose({},seed+i),truths=faults===2?[truth,C.chSecond(truth,seed+i)]:faults==='same'?[truth,C.chTwin(truth,seed+i)]:[truth],pair=faults!==1;
  const sds=truths.map(x=>C.chSd(refT.rows.map(r=>r[refT.header.indexOf(x.column)])));
  const result=await analyse(C.chCsv(table.header,C.chPlant(table.header,table.rows,truths,sds)));
  out.push(pair?{truths,score:C.chScoreAll(truths,result)}:{truth,score:C.chScore(truth,result)});
 }
 return {version:VERSION,seed,rounds,faults,clean:[...clean.keys()],cases:out,summary:faults!==1?summarisePair(out):summarise(out)};
}
const pct=r=>r.n?`${r.k}/${r.n} (${Math.round(100*r.k/r.n)}%)`:'not asked';
function markdownPair(report){
 const head='| Fault kind | Faults | Found | Right explanation | Start within 5 |\n|---|---|---|---|---|';
 const line=(name,row)=>`| ${name} | ${row.faults} | ${pct(row.found)} | ${pct(row.explained)} | ${pct(row.start)} |`;
 const kinds=C.CH_KINDS.filter(k=>report.summary.by[k]),a=report.summary.all;
 return [head,...kinds.map(k=>line(k,report.summary.by[k])),line('**all faults**',{...a,faults:2*a.rounds})].join('\n')+'\n\n'+
  `Rounds: ${a.rounds}. Both faults found: ${pct(a.both)}. No sensor named outside the two planted ones: ${pct(a.sensor)}. Points: ${a.points}/${a.of}.\n`;
}
function markdown(report){
 if(report.faults===2||report.faults==='same')return markdownPair(report);
 const head='| Fault | Rounds | Found | Only that sensor | Right explanation | Start within 5 | Points |\n|---|---|---|---|---|---|---|';
 const line=(name,row)=>`| ${name} | ${row.rounds} | ${pct(row.found)} | ${pct(row.sensor)} | ${pct(row.explained)} | ${pct(row.start)} | ${row.points}/${row.of} |`;
 const kinds=C.CH_KINDS.filter(k=>report.summary.by[k]);
 return [head,...kinds.map(k=>line(k,report.summary.by[k])),line('**all**',report.summary.all)].join('\n')+'\n';
}
if(require.main===module){
 if(process.argv[2]==='--markdown')process.stdout.write(markdown(JSON.parse(fs.readFileSync(0,'utf8'))));
 else main(Number(process.argv[2])||SEED,Number(process.argv[3])||ROUNDS,process.argv[4]==='same'?'same':Number(process.argv[4])===2?2:1).then(r=>process.stdout.write(JSON.stringify(r,null,1)+'\n'),e=>{console.error(e.message);process.exit(1);});
}
module.exports={summarise,summarisePair,markdown,QUESTIONS,VERSION,SEED,ROUNDS};
