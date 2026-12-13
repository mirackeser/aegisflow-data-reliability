// AegisFlow against two simple methods on the real-data trial's planted faults and unmodified pairs.
// Simple methods are strong baselines in time-series anomaly detection (Sarfraz et al., ICML 2024); a method only
// counts as better if it beats them on the same data with the same counting rule.
//
// Methods, each giving the columns it flags in a new window, judged against the window before it (the reference):
//   range        any value outside the reference column's observed minimum and maximum;
//   three_sigma  any value outside the reference column's mean ± 3 standard deviations;
//   aegisflow    any card of the analysis page on the column, and, apart, only its problem cards.
// A planted fault counts as found when the method flags the planted column (any column for duplicate rows) and did
// not flag it in the same window unmodified: the trial's rule. The plantings replay tools/real_data_fault_trial.cjs
// exactly (same seed and order), so aegisflow's counts equal the trial's.
//
//   node tools/baseline_methods.cjs <AirQualityUCI.csv> [normal|sensitive|loose] > methods.json
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765. Nothing is written to the history.
'use strict';
const path=require('path');
const T=require(path.join(__dirname,'real_data_fault_trial.cjs'));
const S=require(path.join(__dirname,'..','apps','local','sensor.js'));
const {wilson}=require(path.join(__dirname,'fault_size_curve.cjs'));

const TRIAL_SEED=20261204;
const values=(rows,c)=>rows.map(r=>r[c]).filter(v=>v!=='').map(Number);

// Columns (by name) with any value outside the reference's [min, max].
function rangeFlags(ref,rows){
 const out=new Set();
 T.NAMES.forEach((name,i)=>{const r=values(ref,i+1),v=values(rows,i+1);if(!r.length||!v.length)return;
  const lo=Math.min(...r),hi=Math.max(...r);if(v.some(x=>x<lo||x>hi))out.add(name);});
 return out;
}
// Columns with any value outside the reference's mean ± 3 standard deviations.
function threeSigmaFlags(ref,rows){
 const out=new Set();
 T.NAMES.forEach((name,i)=>{const r=values(ref,i+1),v=values(rows,i+1);if(r.length<2||!v.length)return;
  const mean=r.reduce((a,b)=>a+b,0)/r.length,sd=Math.sqrt(r.reduce((a,b)=>a+(b-mean)**2,0)/r.length);
  if(v.some(x=>Math.abs(x-mean)>3*sd))out.add(name);});
 return out;
}
// The analysis page's flagged columns: every card, or only problem cards. A card with no column (duplicate rows) is ''.
function aegisFlags(model,problemsOnly){
 const out=new Set();
 for(const c of [...model.findings,...model.inFile]){
  if(problemsOnly&&S.saIsChange(c))continue;
  out.add(c.observation?.column??c.column??'');
 }
 return out;
}
// Found: the planted column newly flagged; for duplicate rows any newly flagged column.
function found(kind,before,after,name){
 const fresh=[...after].filter(c=>!before.has(c));
 return kind==='duplicate'?fresh.length>0:fresh.includes(name);
}
const METHODS=['range','three_sigma','aegisflow_any','aegisflow_problems'];

function summarise(faults,burden){
 const out={faults:{},unmodified:{}};
 for(const m of METHODS){
  const per={};let total=0,planted=0;
  for(const [kind,list] of Object.entries(faults)){
   const f=list.filter(x=>x[m]).length;per[kind]={planted:list.length,found:f};total+=f;planted+=list.length;
  }
  out.faults[m]={...per,all:{planted,found:total,wilson95:wilson(total,planted)}};
  const v=burden.map(b=>b[m]).sort((a,b)=>a-b);
  out.unmodified[m]={pairs:v.length,median_columns:v[Math.floor(v.length/2)],max_columns:v[v.length-1],
   pairs_with_none:v.filter(x=>!x).length,columns_flagged:v.reduce((a,b)=>a+b,0)};
 }
 return out;
}

async function main(src,sens){
 const {reference,run}=await T.client(sens);
 const windows=T.windowsOf(T.load(src)),faults=Object.fromEntries(Object.keys(T.FAULTS).map(k=>[k,[]])),burden=[];
 T.reseed(TRIAL_SEED);
 for(let w=1;w<windows.length;w++){
  const ref=windows[w-1],rows=windows[w],refRates=await reference(ref),plain=await run(rows,refRates);
  const flags=rs=>({range:rangeFlags(ref,rs),three_sigma:threeSigmaFlags(ref,rs)});
  const base={...flags(rows),aegisflow_any:aegisFlags(plain,false),aegisflow_problems:aegisFlags(plain,true)};
  burden.push(Object.fromEntries(METHODS.map(m=>[m,base[m].size])));
  const usable=T.usableColumns(rows,ref);
  if(!usable.length)continue;
  for(const [kind,plant] of Object.entries(T.FAULTS)){
   const col=T.pick(usable),name=T.NAMES[col-1],{rows:bad}=plant(rows,col,T.stats(rows,col)),m=await run(bad,refRates);
   const after={...flags(bad),aegisflow_any:aegisFlags(m,false),aegisflow_problems:aegisFlags(m,true)};
   faults[kind].push({window:w,column:name,...Object.fromEntries(METHODS.map(x=>[x,found(kind,base[x],after[x],name)])),
    trial_rule:T.verdict(kind,T.keys(plain),m,name).hit});
  }
 }
 return {sensitivity:sens,pairs:burden.length,columns:T.NAMES.length,...summarise(faults,burden),
  trial_rule_found:Object.values(faults).flat().filter(x=>x.trial_rule).length};
}

module.exports={rangeFlags,threeSigmaFlags,aegisFlags,found,summarise,METHODS};
if(require.main===module){
 const [src,sens='normal']=process.argv.slice(2);
 if(!src){console.error('usage: node tools/baseline_methods.cjs <AirQualityUCI.csv> [normal|sensitive|loose]');process.exit(2);}
 main(src,sens).then(r=>console.log(JSON.stringify(r,null,1))).catch(e=>{console.error(e.message);process.exit(1);});
}
