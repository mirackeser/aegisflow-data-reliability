// The evidence beside the fixed checks (sensor twin, usual level, the references' own variation) on real sensor data:
// UCI Air Quality (dataset 360), downloaded by the user, never committed. The windows, the six faults and the counting
// rule are those of tools/baseline_methods.cjs.
//
// Methods, each giving the columns it flags in a new window:
//   range, three_sigma  as in tools/baseline_methods.cjs, on all reference files together;
//   problems            the analysis page's problem cards;
//   second_looks        the problem cards without the columns for which the page says that they moved together with the
//                       others, keep their usual level or vary as much between the references, plus the one sensor the
//                       twin singles out. On the page nothing is removed; this counts what the sentences would change;
//   named               only the sensor the twin singles out.
// With 1 reference file each window is judged against the one before, as published. With 3 the three windows before are
// three reference files; the references' own variation needs that many.
//
//   node tools/real_data_second_looks.cjs <AirQualityUCI.csv> <1|3> [part/parts] > cases.json
//   node tools/real_data_second_looks.cjs --markdown cases.json ...
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765 (or AEGIS_BASE); parts can run beside each other, each with
// its own server. Nothing is written to the history.
'use strict';
const fs=require('fs'),path=require('path');
const T=require(path.join(__dirname,'real_data_fault_trial.cjs'));
const B=require(path.join(__dirname,'baseline_methods.cjs'));
const S=require(path.join(__dirname,'..','apps','local','sensor.js'));
const {wilson}=require(path.join(__dirname,'fault_size_curve.cjs'));

const SEED=20261204;  // the published trial's
const METHODS=['range','three_sigma','problems','second_looks','named'];

// Per reason, the problem columns the page's sentences speak for.
function spokenFor(r){
 const problems=B.aegisFlags(r.model,true),own=S.saSameContext(r,r.model),only=names=>[...new Set(names)].filter(n=>problems.has(n));
 return {together:only(S.saTogether(r,r.model)),usual_level:only([...own.sensors,...own.modes]),own_variation:only(S.saOwnSpread(r,r.model))};
}
function flags(r){
 const problems=B.aegisFlags(r.model,true),why=spokenFor(r),drop=new Set(Object.values(why).flat()),odd=r.twin?.isolated;
 return {problems,second_looks:new Set([...[...problems].filter(c=>!drop.has(c)),...(odd?[odd]:[])]),named:new Set(odd?[odd]:[])};
}
async function main(src,refs,part=0,parts=1){
 const {reference,look}=await T.client('normal'),windows=T.windowsOf(T.load(src)),out={references:refs,unmodified:[],planted:[]};
 T.reseed(SEED);
 for(let w=refs;w<windows.length;w++){
  const before=windows.slice(w-refs,w),rows=windows[w],pool=before.flat();
  const usable=T.NAMES.map((n,i)=>i+1).filter(c=>[rows,...before].every(f=>T.stats(f,c).filled>=0.9));
  // Every part plants everything, so the seed gives all parts the same faults; each analyses only its own windows.
  const faults=usable.length?Object.entries(T.FAULTS).map(([kind,plant])=>{const col=T.pick(usable);return {kind,name:T.NAMES[col-1],rows:plant(rows,col,T.stats(rows,col)).rows};}):[];
  if(w%parts!==part)continue;
  const rates=await reference(...before),plain=await look(rows,rates);
  const all=(rs,r)=>({range:B.rangeFlags(pool,rs),three_sigma:B.threeSigmaFlags(pool,rs),...flags(r)}),base=all(rows,plain);
  out.unmodified.push({window:w,columns:Object.fromEntries(METHODS.map(m=>[m,base[m].size])),why:spokenFor(plain),
   named:plain.twin?.isolated||null,twins:(plain.twin?.sensors||[]).filter(s=>s.status!=='no_twin').length,all_together:S.saAllTogether(plain,plain.model)});
  for(const f of faults){
   const r=await look(f.rows,rates),after=all(f.rows,r);
   out.planted.push({window:w,kind:f.kind,column:f.name,named_before:plain.twin?.isolated||null,named:r.twin?.isolated||null,
    found:Object.fromEntries(METHODS.map(m=>[m,B.found(f.kind,base[m],after[m],f.name)]))});
  }
 }
 return out;
}

const merge=list=>({references:list[0].references,unmodified:list.flatMap(c=>c.unmodified),planted:list.flatMap(c=>c.planted)});
const show=(k,n)=>{const [lo,hi]=wilson(k,n).map(x=>Math.round(100*x));return `${k}/${n} (${lo}–${hi}%)`;};
function markdown(c){
 const kinds=[...new Set(c.planted.map(p=>p.kind))],line=cells=>'| '+cells.join(' | ')+' |';
 const median=v=>[...v].sort((a,b)=>a-b)[Math.floor(v.length/2)],sum=v=>v.reduce((a,b)=>a+b,0);
 const out=[`${c.references} reference file(s): ${c.unmodified.length} unmodified windows, ${c.planted.length} planted faults`,'',
  line(['Method',...kinds,'All']),line(['---',...kinds.map(()=>'---'),'---'])];
 for(const m of METHODS)out.push(line([m,...kinds.map(k=>c.planted.filter(p=>p.kind===k&&p.found[m]).length),show(c.planted.filter(p=>p.found[m]).length,c.planted.length)]));
 out.push('',line(['Method','Median columns flagged, of 13','Largest','Windows with none','Flags in all']),line(['---','---','---','---','---']));
 for(const m of METHODS){const v=c.unmodified.map(u=>u.columns[m]);out.push(line([m,median(v),Math.max(...v),v.filter(x=>!x).length,sum(v)]));}
 const why=k=>`${sum(c.unmodified.map(u=>u.why[k].length))} columns in ${c.unmodified.filter(u=>u.why[k].length).length} windows`;
 out.push('',...['together','usual_level','own_variation'].map(k=>`- ${k}: ${why(k)}`),
  `- all findings together: ${c.unmodified.filter(u=>u.all_together).length} windows; sensors with a twin, median: ${median(c.unmodified.map(u=>u.twins))}`);
 const on=c.planted.filter(p=>p.kind!=='duplicate'),fresh=on.filter(p=>p.named&&p.named!==p.named_before);
 out.push(`- unmodified windows in which the twin names a sensor: ${c.unmodified.filter(u=>u.named).length}`,
  `- faults on one sensor: ${show(on.filter(p=>p.named===p.column).length,on.length)} named; newly named ${fresh.length}, of these the faulty sensor ${fresh.filter(p=>p.named===p.column).length}`);
 return out.join('\n');
}

module.exports={METHODS,flags,spokenFor,merge,markdown};
if(require.main===module){
 const [a,...rest]=process.argv.slice(2);
 if(a==='--markdown'&&rest.length)console.log(markdown(merge(rest.map(f=>JSON.parse(fs.readFileSync(f,'utf8'))))));
 else if(!a||!['1','3'].includes(rest[0])){console.error('usage: node tools/real_data_second_looks.cjs <AirQualityUCI.csv> <1|3> [part/parts]');process.exit(2);}
 else{
  const [part,parts]=(rest[1]||'0/1').split('/').map(Number);
  main(a,Number(rest[0]),part,parts).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e.message);process.exit(1);});
 }
}
