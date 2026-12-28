// Labelled-fault trial on real sensor data: UCI Air Quality (dataset 360), downloaded by the user, never committed.
// The year is cut into two-week windows; each window is checked against the one before it, first as it is and then
// once per planted fault. A fault counts as found when the planted run has a problem card on the planted column (any
// card for duplicate timestamps) whose check the unmodified run did not have there. Everything goes through the
// running workbench API and the page's own result logic (sensor.js), at the given sensitivity.
//
//   node tools/real_data_fault_trial.cjs <AirQualityUCI.csv> [normal|sensitive|loose] > trial.json
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765 (or AEGIS_BASE). Nothing is written to the history.
// tools/fault_size_curve.cjs reuses the loading, planting, analysis and counting below.
'use strict';
const fs=require('fs'),path=require('path');
const S=require(path.join(__dirname,'..','apps','local','sensor.js'));
const BASE=process.env.AEGIS_BASE||'http://127.0.0.1:8765',WINDOW=14*24;
const NAMES=['CO_GT','S1_CO','NMHC_GT','C6H6_GT','S2_NMHC','NOx_GT','S3_NOx','NO2_GT','S4_NO2','S5_O3','T_C','RH_pct','AH'];
const LIMITS={T_C:{min:-30,max:50},RH_pct:{min:0,max:100},AH:{min:0},CO_GT:{min:0},NMHC_GT:{min:0},NOx_GT:{min:0},NO2_GT:{min:0},C6H6_GT:{min:0}};

// The original file: semicolons, decimal commas, -200 for a missing value (blanked, as an operator would).
function load(file){
 const rows=[];
 for(const line of fs.readFileSync(file,'utf8').split(/\r?\n/).slice(1)){
  const c=line.split(';');if(!c[0])continue;
  const [d,m,y]=c[0].split('/'),ts=`${y}-${m}-${d}T${c[1].replace(/\./g,':')}`;
  rows.push([ts,...c.slice(2,15).map(v=>{const x=v.replace(',','.');return Number(x)===-200?'':x;})]);
 }
 return rows;
}
const csv=rows=>['ts,'+NAMES.join(','),...rows.map(r=>r.join(','))].join('\n')+'\n';
// A small seeded generator so every run plants the same faults.
let seed=20261204;const rand=()=>{seed=(seed*1103515245+12345)%2147483648;return seed/2147483648;};
const pick=a=>a[Math.floor(rand()*a.length)];
function stats(rows,col){
 const v=rows.map(r=>r[col]).filter(x=>x!=='').map(Number),mean=v.reduce((a,b)=>a+b,0)/v.length;
 return {filled:v.length/rows.length,std:Math.sqrt(v.reduce((a,b)=>a+(b-mean)**2,0)/v.length)};
}
const round=x=>String(Math.round(x*1000)/1000);
// Each fault returns the changed rows and the planted 1-based records. Positions avoid the first and last day.
const FAULTS={
 spike:(rows,col,st,size=10)=>{const out=rows.map(r=>[...r]),at=[];for(let k=0;k<3;k++){let i;do{i=24+Math.floor(rand()*(rows.length-48));}while(out[i][col]===''||at.includes(i+1));
  out[i][col]=round(Number(out[i][col])+size*st.std);at.push(i+1);}return {rows:out,records:at};},
 stuck:(rows,col)=>{const out=rows.map(r=>[...r]),s=24+Math.floor(rand()*(rows.length-72)),v=out[s][col]||out.find(r=>r[col]!=='')[col];
  for(let i=s;i<s+24;i++)out[i][col]=v;return {rows:out,records:Array.from({length:24},(_,k)=>s+k+1)};},
 offset:(rows,col,st,size=2)=>{const out=rows.map(r=>[...r]),s=Math.floor(rows.length/2);
  for(let i=s;i<rows.length;i++)if(out[i][col]!=='')out[i][col]=round(Number(out[i][col])+size*st.std);return {rows:out,records:[s+1]};},
 unit:(rows,col,st,size=10)=>{const out=rows.map(r=>[...r]),s=Math.floor(rows.length/2);
  for(let i=s;i<rows.length;i++)if(out[i][col]!=='')out[i][col]=round(Number(out[i][col])*size);return {rows:out,records:[s+1]};},
 dropout:(rows,col)=>{const out=rows.map(r=>[...r]),s=24+Math.floor(rand()*(rows.length-96));
  for(let i=s;i<s+48;i++)out[i][col]='';return {rows:out,records:Array.from({length:48},(_,k)=>s+k+1)};},
 duplicate:(rows)=>{const out=rows.map(r=>[...r]),s=24+Math.floor(rand()*(rows.length-48));
  out.splice(s,0,...rows.slice(s-5,s).map(r=>[...r]));return {rows:out,records:[s+1]};},
};

// The workbench session: `reference(rows, ...)` makes those files the reference and returns their spike rates; `run(rows,
// refRates)` analyses rows against it with the page's own result logic; `look` adds the evidence beside the checks.
async function client(sens){
 const {token}=await (await fetch(BASE+'/api/session',{headers:{'Sec-Fetch-Site':'same-origin'}})).json();
 const auth={Origin:BASE,Authorization:'Bearer '+token};
 const post=async(p,body,type='application/json',extra={})=>{const r=await fetch(BASE+p,{method:'POST',headers:{...auth,'Content-Type':type,...extra},body});
  const j=await r.json();if(!r.ok)throw new Error(p+' '+r.status+' '+JSON.stringify(j));return j;};
 let references_b64=[];
 const reference=async(...files)=>{const refs=files.map(rows=>Buffer.from(csv(rows)));references_b64=refs.map(r=>r.toString('base64'));
  await post('/api/baselines/save',JSON.stringify({name:'_analysis',references_b64,analysis:true}));
  return S.saRefRates(await Promise.all(refs.map(ref=>post('/api/profile',ref,'text/csv',{'X-Sensitivity':sens}))));};
 const run=async(rs,refRates)=>{const cur=Buffer.from(csv(rs)),body=JSON.stringify({name:'_analysis',csv_b64:cur.toString('base64')});
  const [comparison,inv,profile]=await Promise.all([post('/api/baselines/compare',body),post('/api/baselines/investigate',body),
   post('/api/profile',cur,'text/csv',{'X-Sensitivity':sens})]);
  return S.saModel(comparison,inv.investigation,profile,S.saLimitHits(S.saParseCsv(cur.toString('utf8')),LIMITS),refRates);};
 const look=async(rs,refRates)=>{const csv_b64=Buffer.from(csv(rs)).toString('base64');
  const [model,inside]=await Promise.all([run(rs,refRates),post('/api/baselines/segments',JSON.stringify({name:'_analysis',csv_b64,references_b64}))]);
  return S.saWithin({...inside,model});};
 return {reference,run,look};
}
const windowsOf=all=>{const windows=[];for(let i=0;i+WINDOW<=all.length;i+=WINDOW)windows.push(all.slice(i,i+WINDOW));return windows;};
// Every check|column a result shows, problems and changes alike.
const keys=m=>{const out=new Set();
 for(const f of m.findings)for(const c of [f.observation.check,...(f.also||[])])out.add(c+'|'+(f.observation.column||''));
 for(const p of m.inFile)for(const c of [p.check,...(p.also||[])])out.add(c+'|'+(p.column||''));return out;};
// Whether a planted fault was found (a new check on the planted column; any new check for duplicates) and whether it
// shows among the problems, not only among the changes to review.
function verdict(kind,before,m,name){
 const fresh=[...keys(m)].filter(k=>!before.has(k));
 const inProblems=[...m.findings,...m.inFile].filter(c=>!S.saIsChange(c)).some(c=>{const ck=c.observation?.check??c.check,col=c.observation?.column??c.column??'';
  return !before.has(ck+'|'+col)&&(kind==='duplicate'||col===name);});
 const hit=kind==='duplicate'?fresh.length>0:fresh.some(k=>k.endsWith('|'+name));
 return {hit,inProblems:hit&&inProblems};
}
// Columns at least 90 % filled in both windows, so a fault is planted on a working sensor.
const usableColumns=(rows,prev)=>NAMES.map((n,i)=>i+1).filter(c=>stats(rows,c).filled>=0.9&&stats(prev,c).filled>=0.9);
const reseed=s=>{seed=s;};

async function main(src,sens){
 const {reference,run}=await client(sens);
 const windows=windowsOf(load(src));
 const pairs=[],results=Object.fromEntries(Object.keys(FAULTS).map(k=>[k,{planted:0,found:0,missed:[]}]));
 // Each distribution shift's size against the reference column's whole range (saShiftSeverity), on the unmodified
 // pairs and for the planted faults, with whether it stayed a change: the data behind the threshold 1 (SA_SEVERE).
 const shifts={unmodified:[],planted:{}};
 const shiftCards=m=>m.findings.filter(f=>f.observation.check==='distribution_shift')
  .map(f=>({column:f.observation.column,ratio:S.saShiftSeverity(f.finding,m.refRates),change:S.saIsChange(f)}));
 for(let w=1;w<windows.length;w++){
  const rows=windows[w],refRates=await reference(windows[w-1]);
  const plain=await run(rows,refRates),before=keys(plain);shifts.unmodified.push(...shiftCards(plain));
  // One entry per problem card, by its main check; in-file spikes and shifts also say whether they count for being
  // more frequent or larger than the reference's.
  const cards=[...plain.findings.map(f=>f.observation.check),...plain.inFile.map(p=>S.SA_RELATIVE.includes(p.check)?
   p.check+((p.detail?.peak??0)>S.SA_PEAK*(refRates['peak|'+p.check+'|'+p.column]||0)?':larger':':more_often'):p.check)];
  pairs.push({window:w,from:rows[0][0],problems:plain.count,definite:plain.problems,review:plain.changes,checks:[...new Set(cards.map(c=>c.split(':')[0]))],cards});
  const usable=usableColumns(rows,windows[w-1]);
  if(!usable.length)continue;
  for(const [kind,plant] of Object.entries(FAULTS)){
   const col=pick(usable),{rows:bad}=plant(rows,col,stats(rows,col)),m=await run(bad,refRates),name=NAMES[col-1];
   if(!before.has('distribution_shift|'+name))(shifts.planted[kind]??=[]).push(...shiftCards(m).filter(c=>c.column===name));
   const {hit,inProblems}=verdict(kind,before,m,name);
   results[kind].planted++;if(hit)results[kind].found++;else results[kind].missed.push(`${rows[0][0].slice(0,10)} ${name}`);
   if(inProblems)results[kind].in_problems=(results[kind].in_problems||0)+1;
  }
 }
 const counts=pairs.map(p=>p.problems).sort((a,b)=>a-b),tally={};
 const round=x=>x===null?null:Math.round(x*100)/100;
 const shiftSummary=v=>{const r=v.map(c=>c.ratio).filter(x=>x!==null);
  return {cards:v.length,changes:v.filter(c=>c.change).length,min:r.length?round(Math.min(...r)):null,max:r.length?round(Math.max(...r)):null};};
 const med=k=>{const v=pairs.map(p=>p[k]).sort((a,b)=>a-b);return {median:v[Math.floor(v.length/2)],max:v[v.length-1],zero:v.filter(x=>!x).length};};
 for(const p of pairs)for(const c of p.checks)tally[c]=(tally[c]||0)+1;
 const byCard={};for(const p of pairs)for(const c of p.cards)byCard[c]=(byCard[c]||0)+1;
 console.log(JSON.stringify({sensitivity:sens,windows:windows.length,pairs:pairs.length,
  unmodified:{zero:counts.filter(c=>!c).length,median:counts[Math.floor(counts.length/2)],max:counts[counts.length-1],definite:med('definite'),review:med('review'),pairs_with_check:tally,cards_by_check:byCard,per_pair:pairs},
  faults:results,shift_sizes:{unmodified:shiftSummary(shifts.unmodified),
   planted:Object.fromEntries(Object.entries(shifts.planted).map(([k,v])=>[k,shiftSummary(v)]))}},null,1));
}

module.exports={NAMES,LIMITS,WINDOW,load,csv,stats,FAULTS,rand,pick,reseed,client,windowsOf,keys,verdict,usableColumns};
if(require.main===module){
 const [src,sens='normal']=process.argv.slice(2);
 if(!src){console.error('usage: node tools/real_data_fault_trial.cjs <AirQualityUCI.csv> [normal|sensitive|loose]');process.exit(2);}
 main(src,sens).catch(e=>{console.error(e.message);process.exit(1);});
}
