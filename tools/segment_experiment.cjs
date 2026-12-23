// SPDX-License-Identifier: Apache-2.0
// Controlled fault-injection experiment on synthetic data with known labels: how often each method flags a planted
// fault, how often it flags a healthy file, and where the change-point evidence puts the start of a level change.
//
// Methods, on the same files:
//  * range        - any new value outside the reference's [min, max];
//  * three_sigma  - any new value outside the reference mean +/- 3 standard deviations;
//  * aegis        - any new card of the analysis page (problems and changes to review), exactly as the page builds it;
//  * aegis_problem- a new card under "Problems" only;
//  * segments     - strong change or drift evidence (A20, aegisflow_dr.segments) on the sensor;
//  * aegis_plus   - aegis or segments.
// A file is one sensor pair (s1 faulty or healthy, s2 always healthy) of 336 hourly records against one reference
// window of the same length. Every method is scored on s1 ("hits") and on the untouched s2 ("other", a false alarm
// whenever it fires). Everything is seeded, so a run repeats exactly. The labels exist only because the data
// is synthetic: nothing here measures precision on real data.
//
// Two sets with the same design and different seeds: "development" (seed 20261222), the one looked at while the
// method was fixed, and "held_out" (seed 20261223), run once for the reported numbers. A third set, "period_mismatch",
// has references with a 24-record cycle and new files with a 30-record one. "held_out" exposed wrong automatic
// corrections, and the A30 rule was changed after it; "held_out_2" and "period_mismatch_2" (new seeds, same design)
// were generated afterwards and run once for the final numbers. With an output folder every case's two
// files and its label are written there for tools/correction_quality.py.
//
//   node tools/segment_experiment.cjs [development|held_out|period_mismatch|held_out_2|period_mismatch_2] [folder] > experiment.json
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765 (or the address in AEGIS_BASE; give the experiment its own
// server and state folder, since an analysis made in a browser on the same server replaces the shared baseline). Nothing is
// written to the history.
'use strict';
const path=require('path');
const S=require(path.join(__dirname,'..','apps','local','sensor.js'));
const BASE=process.env.AEGIS_BASE||'http://127.0.0.1:8765',N=336,VERSION='segment-experiment-v1';
const SETS={development:20261222,held_out:20261223,period_mismatch:20261224,held_out_2:20261225,period_mismatch_2:20261226};
const PERIODS=[24,48];
const NOISE=[0.5,1,2],CYCLES=[0,2],STARTS=[0.25,0.5,0.75],SIZES=[0.5,1,2,3],DRIFTS=[1,2,3,4];
const OTHER=['spike','stuck','unit','dropout','duplicate','missing_values','timestamp_irregular'];
const SEEDS=2,HEALTHY_SEEDS=10;

let state=0;const rand=()=>{state=(state*1103515245+12345)%2147483648;return state/2147483648;};
const gauss=()=>{let u=0,v=0;while(!u)u=rand();while(!v)v=rand();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);};
const r3=x=>String(Math.round(x*1000)/1000);
// Hourly stamps from a day offset; a daily cycle of amplitude ``cycle`` and Gaussian noise of ``noise``.
function window(day,noise,cycle,period=24){
 const rows=[];
 for(let i=0;i<N;i++){
  const t=new Date(Date.UTC(2026,0,1+day,0,0,0)+i*3600e3).toISOString().slice(0,19);
  const wave=cycle*Math.sin(2*Math.PI*i/period);
  rows.push([t,20+wave+noise*gauss(),50+5*Math.sin(2*Math.PI*i/24)+gauss()]);
 }
 return rows;
}
const csv=rows=>['ts,s1,s2',...rows.map(r=>[r[0],...r.slice(1).map(v=>v===''?'':r3(v))].join(','))].join('\n')+'\n';
// Faults on s1 (column 1). ``start`` is the first faulty record (0-based); sizes are in the value's units.
const FAULTS={
 offset:(rows,{start,size})=>rows.map((r,i)=>i>=start?[r[0],r[1]+size,r[2]]:r),
 drift:(rows,{start,size})=>rows.map((r,i)=>i>=start?[r[0],r[1]+size*(i-start)/(N-1-start),r[2]]:r),
 spike:rows=>rows.map((r,i)=>[100,200,300].includes(i)?[r[0],r[1]+12,r[2]]:r),
 stuck:rows=>rows.map((r,i)=>i>=150&&i<174?[r[0],rows[150][1],r[2]]:r),
 unit:rows=>rows.map((r,i)=>i>=168?[r[0],r[1]*10,r[2]]:r),
 dropout:rows=>rows.map((r,i)=>i>=120&&i<168?[r[0],'',r[2]]:r),
 duplicate:rows=>[...rows.slice(0,200),...rows.slice(195,200),...rows.slice(200)],
 missing_values:rows=>rows.map(r=>rand()<0.1?[r[0],'',r[2]]:r),
 timestamp_irregular:rows=>rows.map((r,i)=>i%37===5?[new Date(Date.parse(r[0]+'Z')+1800e3).toISOString().slice(0,19),r[1],r[2]]:r),
};

async function client(){
 const {token}=await (await fetch(BASE+'/api/session',{headers:{'Sec-Fetch-Site':'same-origin'}})).json();
 const auth={Origin:BASE,Authorization:'Bearer '+token};
 const post=async(p,body,type='application/json',extra={})=>{const r=await fetch(BASE+p,{method:'POST',headers:{...auth,'Content-Type':type,...extra},body});
  const j=await r.json();if(!r.ok)throw new Error(p+' '+r.status+' '+JSON.stringify(j));return j;};
 return async(refRows,curRows)=>{
  const ref=Buffer.from(csv(refRows)),cur=Buffer.from(csv(curRows)),refs=[ref.toString('base64')];
  await post('/api/baselines/save',JSON.stringify({name:'_analysis',references_b64:refs,analysis:true}));
  const refRates=S.saRefRates([await post('/api/profile',ref,'text/csv',{'X-Sensitivity':'normal'})]);
  const body=JSON.stringify({name:'_analysis',csv_b64:cur.toString('base64')});
  const [comparison,inv,profile,seg]=await Promise.all([post('/api/baselines/compare',body),post('/api/baselines/investigate',body),
   post('/api/profile',cur,'text/csv',{'X-Sensitivity':'normal'}),
   post('/api/baselines/segments',JSON.stringify({name:'_analysis',csv_b64:cur.toString('base64'),references_b64:refs}))]);
  return {model:S.saModel(comparison,inv.investigation,profile,[],refRates),segments:seg.segments};
 };
}
const cards=m=>[...m.findings.map(f=>({card:f,column:f.observation.column||''})),...m.inFile.map(p=>({card:p,column:p.column||''}))];
function methods(refRows,curRows,{model,segments},column){
 const values=c=>curRows.map(r=>r[c]).filter(v=>v!==''),ref=c=>refRows.map(r=>r[c]).filter(v=>v!=='');
 const mean=a=>a.reduce((x,y)=>x+y,0)/a.length,sd=a=>{const m=mean(a);return Math.sqrt(a.reduce((x,y)=>x+(y-m)**2,0)/a.length);};
 const cols=column?[column]:[1,2],name=c=>'s'+c;
 const range=cols.some(c=>{const r=ref(c),lo=Math.min(...r),hi=Math.max(...r);return values(c).some(v=>v<lo||v>hi);});
 const sigma=cols.some(c=>{const r=ref(c),m=mean(r),s=sd(r);return values(c).some(v=>Math.abs(v-m)>3*s);});
 const on=c=>c.column===''||cols.map(name).includes(c.column);
 const aegis=cards(model).some(on),problem=cards(model).filter(on).some(c=>!S.saIsChange(c.card));
 const strong=(segments?.columns||[]).filter(c=>cols.map(name).includes(c.column)&&(c.change?.evidence==='strong'||c.drift.evidence==='strong'));
 return {range,three_sigma:sigma,aegis,aegis_problem:problem,segments:strong.length>0,aegis_plus:aegis||strong.length>0};
}
const METHODS=['range','three_sigma','aegis','aegis_problem','segments','aegis_plus'];

function cases(set){
 const out=[];let day=0;
 const pair=(noise,cycle,period=24,curPeriod=period)=>{day+=30;return [window(day,noise,cycle,period),window(day+14,noise,cycle,curPeriod)];};
 if(set.startsWith('period_mismatch')){
  for(const noise of NOISE){
   for(let s=0;s<HEALTHY_SEEDS;s++){const [ref,cur]=pair(noise,2,24,30);out.push({kind:'healthy',noise,cycle:2,period:30,ref,cur});}
   for(const size of [1,2,3]){const [ref,cur]=pair(noise,2,24,30);out.push({kind:'offset',noise,cycle:2,period:30,start:168,size,ref,cur:FAULTS.offset(cur,{start:168,size})});}
   for(const size of [2,4]){const [ref,cur]=pair(noise,2,24,30);out.push({kind:'drift',noise,cycle:2,period:30,start:0,size,ref,cur:FAULTS.drift(cur,{start:0,size})});}
  }
  return out;
 }
 for(const noise of NOISE)for(const cycle of CYCLES)for(const period of cycle?PERIODS:[24]){
  for(let s=0;s<HEALTHY_SEEDS;s++){const [ref,cur]=pair(noise,cycle,period);out.push({kind:'healthy',noise,cycle,period,ref,cur});}
  for(let s=0;s<SEEDS;s++){
   for(const start of STARTS)for(const size of SIZES){const [ref,cur]=pair(noise,cycle,period),at=Math.round(start*N);
    out.push({kind:'offset',noise,cycle,period,start:at,size,ref,cur:FAULTS.offset(cur,{start:at,size})});}
   for(const start of [0,0.5])for(const size of DRIFTS){const [ref,cur]=pair(noise,cycle,period),at=Math.round(start*N);
    out.push({kind:'drift',noise,cycle,period,start:at,size,ref,cur:FAULTS.drift(cur,{start:at,size})});}
   for(const kind of OTHER){const [ref,cur]=pair(noise,cycle,period);out.push({kind,noise,cycle,period,ref,cur:FAULTS[kind](cur)});}
  }
 }
 return out;
}

async function main(set,folder){
 if(!(set in SETS))throw new Error('set must be one of '+Object.keys(SETS).join(', '));
 state=SETS[set];
 const run=await client(),out=[],fs=require('fs');
 if(folder)fs.mkdirSync(folder,{recursive:true});
 const all=cases(set);
 for(const [n,c] of all.entries()){
  const result=await run(c.ref,c.cur),hits=methods(c.ref,c.cur,result,1),other=methods(c.ref,c.cur,result,2);
  const s1=(result.segments?.columns||[]).find(x=>x.column==='s1');
  const located=s1?.change&&s1.change.evidence==='strong'?s1.change.record-1:null;
  const id=set+'-'+String(n).padStart(4,'0');
  if(folder){fs.writeFileSync(path.join(folder,id+'.ref.csv'),csv(c.ref));fs.writeFileSync(path.join(folder,id+'.cur.csv'),csv(c.cur));}
  out.push({id,kind:c.kind,noise:c.noise,cycle:c.cycle,period:c.period,start:c.start??null,size:c.size??null,hits,other,
   located,change_evidence:s1?.change?.evidence??null,shape:s1?.change?.shape??null,drift:s1?.drift?.evidence??null,
   period_check:s1?.period_check??null});
 }
 console.log(JSON.stringify({version:VERSION,set,seed:SETS[set],records:N,noise:NOISE,cycles:CYCLES,periods:PERIODS,starts:STARTS,
  sizes:SIZES,drifts:DRIFTS,segments_version:'segments-v1',methods:METHODS,cases:out},null,0));
}
module.exports={FAULTS,window,csv,METHODS};
if(require.main===module)main(process.argv[2]||'development',process.argv[3]).catch(e=>{console.error(e.message);process.exit(1);});
