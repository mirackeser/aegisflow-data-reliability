// SPDX-License-Identifier: Apache-2.0
// Which evidence layer finds which fault: a seeded benchmark with one command. For every group a fresh synthetic
// reference and healthy file come from aegisflow_dr.hypotheses_eval.scenario (groups 3000+, outside every evaluation
// corpus). Each healthy file is analysed once unmodified (false alarms) and once per fault kind, planted exactly as
// the analysis page's challenge mode plants it (apps/local/challenge.js). Every analysis runs all layers together;
// the layers' outputs are then counted alone and together:
//
//   reference  the comparison with the reference (distribution, schema, empty values) and its mechanism probes
//   in_file    the file's own checks (spike, stuck run, empty run, level shift, time order ...)
//   segments   the change point and slow-drift test inside the file
//   all        what the analysis page shows: the union of the three
//
// Counting is per sensor: in a planted file the planted sensor is a true positive when the layer names it, every
// other sensor it names is a false positive; in an unmodified file every named sensor is a false alarm. Synthetic
// data with known labels: this measures the layers on these faults, not precision on plant data.
//
//   node tools/layer_benchmark.cjs [seed] [groups] > layers.json
//   node tools/layer_benchmark.cjs --markdown < layers.json
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765 (or AEGIS_BASE) with its own state folder, and python3
// with PYTHONPATH=src for the scenario files (or AEGIS_PYTHON). Nothing is written to the history.
'use strict';
const fs=require('fs'),path=require('path'),{execFileSync}=require('child_process');
const ROOT=path.join(__dirname,'..'),HERE=path.join(ROOT,'apps','local');
const S=require(path.join(HERE,'sensor.js')),C=require(path.join(HERE,'challenge.js'));
const BASE=process.env.AEGIS_BASE||'http://127.0.0.1:8765',VERSION='layer-benchmark-v1',SEED=20261228,GROUPS=30,FIRST_GROUP=3000;
const LAYERS=['reference','in_file','segments','all'];

// What each layer names: sensor -> set of checks. ``all`` is the union, the same columns chAnswer counts.
function layersOf(r){
 const m=r.model,out=Object.fromEntries(LAYERS.map(l=>[l,new Map()]));
 const add=(layer,column,what)=>{if(!column)return;for(const l of [layer,'all']){if(!out[l].has(column))out[l].set(column,new Set());out[l].get(column).add(what);}};
 for(const f of m.findings){add('reference',f.observation.column,f.observation.check);for(const a of f.also||[])add('reference',f.observation.column,a);
  for(const hp of f.supported)add('reference',f.observation.column,'mech:'+hp.mechanism);}
 for(const p of m.inFile)add('in_file',p.column,p.check);
 for(const seg of r.segments?.columns||[]){if(seg.change?.evidence==='strong')add('segments',seg.column,'change');if(seg.drift?.evidence==='strong')add('segments',seg.column,'drift');}
 return out;
}
const blank=()=>({tp:0,fn:0,fp:0,planted:0});
// One planted case: per layer, was the planted sensor named, and how many others were.
function scoreCase(truth,layers){
 const out={};
 for(const l of LAYERS){const named=layers[l];out[l]={hit:named.has(truth.column),others:[...named.keys()].filter(c=>c!==truth.column).length};}
 return out;
}
const ratio=(a,b)=>b?a/b:null;
function metrics(c){
 const precision=ratio(c.tp,c.tp+c.fp),recall=ratio(c.tp,c.tp+c.fn);
 return {...c,precision,recall,f1:precision!==null&&recall!==null&&precision+recall?2*precision*recall/(precision+recall):null};
}
// Wilson score interval (95%) for k of n: honest bounds also for 0/n and n/n.
function wilson(k,n,z=1.959964){
 if(!n)return null;
 const p=k/n,d=1+z*z/n,c=(p+z*z/(2*n))/d,h=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;
 return [Math.max(0,c-h),Math.min(1,c+h)];
}
// Exact McNemar test on paired cases: b = only the first method found it, c = only the second. Two-sided binomial
// p-value of the discordant pairs under "both are equally good".
function mcnemar(b,c){
 const n=b+c;if(!n)return {b,c,p:1};
 let tail=0,term=Math.pow(0.5,n);
 for(let i=0;i<=Math.min(b,c);i++){tail+=term;term*=(n-i)/(i+1);}
 return {b,c,p:Math.min(1,2*tail)};
}
// Matthews correlation coefficient from a sensor-level confusion matrix.
function mcc(tp,fp,tn,fn){
 const d=Math.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn));
 return d?(tp*tn-fp*fn)/d:null;
}
function quantile(xs,q){
 if(!xs.length)return null;
 const s=[...xs].sort((a,b)=>a-b),i=(s.length-1)*q,lo=Math.floor(i),hi=Math.ceil(i);
 return s[lo]+(s[hi]-s[lo])*(i-lo);
}
// cases: [{truth, layers:{layer:{hit,others}}, place}], clean: [{layer:{named}}], sensors per file, times in ms.
function summarise(cases,clean,sensors,times){
 const by={},all=Object.fromEntries(LAYERS.map(l=>[l,blank()]));
 for(const c of cases){
  const row=by[c.truth.kind]||(by[c.truth.kind]=Object.fromEntries(LAYERS.map(l=>[l,blank()])));
  for(const l of LAYERS)for(const t of [row[l],all[l]]){t.planted++;if(c.layers[l].hit)t.tp++;else t.fn++;t.fp+=c.layers[l].others;}
 }
 const alarms=Object.fromEntries(LAYERS.map(l=>{const named=clean.reduce((a,x)=>a+x[l],0),checked=clean.length*sensors;
  return [l,{named,checked,rate:ratio(named,checked),files:clean.filter(x=>x[l]>0).length,of:clean.length}];}));
 // Pooled precision counts the false alarms of the unmodified files too.
 const pooled=Object.fromEntries(LAYERS.map(l=>{
  const m=metrics({...all[l],fp:all[l].fp+alarms[l].named});
  // Sensor-level negatives: every sensor of an unmodified file, and every unplanted sensor of a planted file.
  const negatives=alarms[l].checked+all[l].planted*(sensors-1),tn=negatives-m.fp;
  return [l,{...m,recall_ci:wilson(m.tp,m.planted),specificity:ratio(tn,negatives),tn,mcc:mcc(m.tp,m.fp,tn,m.fn)}];}));
 for(const l of LAYERS)alarms[l].ci=wilson(alarms[l].named,alarms[l].checked);
 // Is the union better than each layer alone, on the same planted cases?
 const paired=Object.fromEntries(LAYERS.filter(l=>l!=='all').map(l=>[l,mcnemar(cases.filter(c=>c.layers.all.hit&&!c.layers[l].hit).length,cases.filter(c=>!c.layers.all.hit&&c.layers[l].hit).length)]));
 const offs=cases.filter(c=>c.place).map(c=>c.place.off),located=cases.filter(c=>C.CH_FAULTS[c.truth.kind].start);
 return {by:Object.fromEntries(Object.entries(by).map(([k,row])=>[k,Object.fromEntries(LAYERS.map(l=>[l,metrics(row[l])]))])),
  pooled,alarms,paired,
  location:{asked:located.length,placed:offs.length,within:offs.filter(o=>o<=C.CH_START_TOL).length,median:quantile(offs,0.5),p95:quantile(offs,0.95)},
  time:{analyses:times.length,median_ms:quantile(times,0.5),p95_ms:quantile(times,0.95)}};
}

function scenarioFiles(first,count){
 const py=process.env.AEGIS_PYTHON||'python3';
 const code='import json,sys\nfrom aegisflow_dr.hypotheses_eval import scenario\nout=[]\n'+
  'for g in range(int(sys.argv[1]),int(sys.argv[1])+int(sys.argv[2])):\n refs,cur,as_of,_=scenario(g,"clean")\n'+
  ' out.append({"group":g,"reference":refs[0].decode(),"current":cur.decode(),"as_of":as_of})\nprint(json.dumps(out))\n';
 return JSON.parse(execFileSync(py,['-c',code,String(first),String(count)],{env:{...process.env,PYTHONPATH:path.join(ROOT,'src')},maxBuffer:1<<28}));
}
// The eight kinds of the published run. The challenge page has more by now; the list and its order fix the seeds.
const KINDS=['offset','unit','noise','stuck','gap','scattered','spike','drift'];
async function client(){
 const {token}=await (await fetch(BASE+'/api/session',{headers:{'Sec-Fetch-Site':'same-origin'}})).json();
 const auth={Origin:BASE,Authorization:'Bearer '+token};
 const post=async(p,body,type='application/json',extra={})=>{const r=await fetch(BASE+p,{method:'POST',headers:{...auth,'Content-Type':type,...extra},body});
  const j=await r.json();if(!r.ok)throw new Error(p+' '+r.status+' '+JSON.stringify(j));return j;};
 return async(refText,asOf)=>{
  const refs=[Buffer.from(refText).toString('base64')];
  await post('/api/baselines/save',JSON.stringify({name:'_analysis',references_b64:refs,analysis:true}));
  const refRates=S.saRefRates([await post('/api/profile',refText,'text/csv',{'X-Sensitivity':'normal'})]);
  return async text=>{
   const started=performance.now(),cur=Buffer.from(text),csv_b64=cur.toString('base64'),body=JSON.stringify({name:'_analysis',csv_b64,as_of:asOf});
   const [comparison,inv,profile,seg]=await Promise.all([post('/api/baselines/compare',body),post('/api/baselines/investigate',body),
    post('/api/profile',cur,'text/csv',{'X-Sensitivity':'normal'}),
    post('/api/baselines/segments',JSON.stringify({name:'_analysis',csv_b64,references_b64:refs})).then(v=>v.segments,()=>null)]);
   return {result:{model:S.saModel(comparison,inv.investigation,profile,[],refRates),segments:seg},ms:performance.now()-started};
  };
 };
}
async function main(seed,groups){
 const files=scenarioFiles(FIRST_GROUP,groups),connect=await client(),cases=[],clean=[],times=[];
 let sensors=null;
 for(const [gi,f] of files.entries()){
  const analyse=await connect(f.reference,f.as_of),table=C.chRows(f.current),ref=C.chRows(f.reference);
  sensors=C.CH_SENSORS.filter(s=>table.header.includes(s)).length;
  const base=await analyse(f.current);times.push(base.ms);
  const named=layersOf(base.result);clean.push(Object.fromEntries(LAYERS.map(l=>[l,named[l].size])));
  for(const [ki,kind] of KINDS.entries()){
   const truth=C.chChoose({kind},seed+gi*KINDS.length+ki),sd=C.chSd(ref.rows.map(r=>r[ref.header.indexOf(truth.column)]));
   const run=await analyse(C.chCsv(table.header,C.chInject(table.header,table.rows,truth,sd)));times.push(run.ms);
   const score=C.chScore(truth,run.result);
   cases.push({group:f.group,truth,layers:scoreCase(truth,layersOf(run.result)),place:score.place});
  }
 }
 return {version:VERSION,seed,groups:{first:FIRST_GROUP,count:groups},sensors,kinds:KINDS,cases,clean,summary:summarise(cases,clean,sensors,times)};
}

const pct=v=>v===null?'—':Math.round(100*v)+'%';
const ci=v=>v?` [${(100*v[0]).toFixed(1)}–${(100*v[1]).toFixed(1)}%]`:'';
const pval=p=>p<0.001?'< 0.001':p.toFixed(3);
const NAMES={reference:'Reference only',in_file:'In-file only',segments:'Segments only',all:'All (AegisFlow)'};
function markdown(report){
 const s=report.summary,lines=[];
 lines.push('**Planted sensor found (recall), by fault and layer**','','| Fault | '+LAYERS.map(l=>NAMES[l]).join(' | ')+' |','|---|'+LAYERS.map(()=>'---').join('|')+'|');
 for(const k of report.kinds.filter(k=>s.by[k]))lines.push('| '+k+' | '+LAYERS.map(l=>`${s.by[k][l].tp}/${s.by[k][l].planted}`).join(' | ')+' |');
 lines.push('','**Pooled over all planted and unmodified files** (95% Wilson interval in brackets; sensor-level counts)','',
  '| Layer | Recall | Precision | Specificity | F1 | MCC | False alarms on unmodified files (sensors) | Unmodified files with any alarm |','|---|---|---|---|---|---|---|---|');
 for(const l of LAYERS){const p=s.pooled[l],a=s.alarms[l];
  lines.push(`| ${NAMES[l]} | ${pct(p.recall)} (${p.tp}/${p.planted})${ci(p.recall_ci)} | ${pct(p.precision)} | ${pct(p.specificity)} | ${p.f1===null?'—':p.f1.toFixed(2)} | ${p.mcc===null?'—':p.mcc.toFixed(2)} | ${a.named}/${a.checked}${ci(a.ci)} | ${a.files}/${a.of} |`);}
 lines.push('','**All layers against each layer alone** (exact McNemar test on the same planted cases)','','| Layer alone | Only all found | Only the layer found | p |','|---|---|---|---|');
 for(const [l,m] of Object.entries(s.paired))lines.push(`| ${NAMES[l]} | ${m.b} | ${m.c} | ${pval(m.p)} |`);
 const loc=s.location;
 lines.push('',`**Start of a step fault (offset, unit):** a strong change point on the planted sensor in ${loc.placed}/${loc.asked} files; `+
  `within ${C.CH_START_TOL} records of the true start in ${loc.within}/${loc.asked}; error median ${loc.median===null?'—':loc.median} records, p95 ${loc.p95===null?'—':loc.p95.toFixed(1)}.`);
 lines.push('',`**Time per analysis** (four local requests in parallel, ${s.time.analyses} analyses): median ${Math.round(s.time.median_ms)} ms, p95 ${Math.round(s.time.p95_ms)} ms.`);
 return lines.join('\n')+'\n';
}
if(require.main===module){
 if(process.argv[2]==='--markdown')process.stdout.write(markdown(JSON.parse(fs.readFileSync(0,'utf8'))));
 else main(Number(process.argv[2])||SEED,Number(process.argv[3])||GROUPS).then(r=>process.stdout.write(JSON.stringify(r,null,1)+'\n'),e=>{console.error(e.message);process.exit(1);});
}
module.exports={KINDS,wilson,mcnemar,mcc,LAYERS,layersOf,scoreCase,metrics,quantile,summarise,markdown,VERSION,SEED,GROUPS,FIRST_GROUP};
