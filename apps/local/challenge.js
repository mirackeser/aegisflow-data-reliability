// SPDX-License-Identifier: Apache-2.0
// "Challenge the system": a person picks a fault (or lets the page pick one in secret), the page plants it in a copy
// of the healthy example file, the normal analysis runs on that copy, and only then the planted fault is revealed and
// the analysis is scored against it. The planting happens here, in the browser, on synthetic example data: no file
// of the user is changed and nothing about the fault is sent to the server or the agents.
'use strict';

// Fault kinds, the size choices of each and the catalog mechanism a fixed probe should support for it (null: no
// mechanism, the fault is judged by the check that names it). ``any``: one of these answers is the right explanation;
// ``all``: every one of them is needed, for a fault made of two.
const CH_FAULTS={
 offset:{sizes:[1,2,3],mechanism:'calibration_offset',start:true},
 unit:{sizes:[10],mechanism:'unit_change',start:true},
 noise:{sizes:[2,3,4],mechanism:'noise_increase',start:false},
 stuck:{sizes:[1],mechanism:'stuck_sensor',start:false},
 gap:{sizes:[40,80,120],mechanism:'field_outage',start:false},
 scattered:{sizes:[40,80,120],mechanism:'intermittent_loss',start:false},
 spike:{sizes:[3,6,10],mechanism:null,check:'outlier',start:false},
 drift:{sizes:[1,2,3],mechanism:null,any:['drift','distribution_shift','change'],start:false},
 intermittent:{sizes:[2,3,4],mechanism:null,any:['level_shift','distribution_shift','outlier','mech:noise_increase'],start:false},
 replacement:{sizes:[1.5,2],mechanism:null,any:['change','distribution_shift','level_shift'],start:true},
 offset_spike:{sizes:[1,2,3],mechanism:null,all:['mech:calibration_offset','outlier'],start:true}};
const CH_KINDS=Object.keys(CH_FAULTS),CH_SENSORS=['temp_c','pressure_kpa','flow_lpm'];
const CH_START_MIN=100,CH_START_MAX=300,CH_START_TOL=5,CH_SPIKE_SD=8,CH_BLOCK=20,CH_SPIKES=6;

// A small seeded generator (mulberry32), so a round can be replayed from its seed.
function chRandom(seed){
 let a=seed>>>0;
 return ()=>{a=a+0x6D2B79F5>>>0;let x=a;x=Math.imul(x^x>>>15,x|1);x^=x+Math.imul(x^x>>>7,x|61);return ((x^x>>>14)>>>0)/4294967296;};
}
const chPick=(rnd,list)=>list[Math.floor(rnd()*list.length)];
// The planted fault: every 'secret' choice is drawn from the seed.
function chChoose(choice,seed){
 const rnd=chRandom(seed);
 const kind=choice.kind&&choice.kind!=='secret'?choice.kind:chPick(rnd,CH_KINDS);
 const column=choice.column&&choice.column!=='secret'?choice.column:chPick(rnd,CH_SENSORS);
 const sizes=CH_FAULTS[kind].sizes,size=choice.size&&choice.size!=='secret'&&sizes.includes(Number(choice.size))?Number(choice.size):chPick(rnd,sizes);
 const start=CH_START_MIN+Math.floor(rnd()*(CH_START_MAX-CH_START_MIN+1));
 return {kind,column,size,start,seed};
}
// A second secret fault for a two-fault round: always drawn, always on another sensor than the first one.
function chSecond(first,seed){
 const s=(seed^0x9e3779b9)>>>0,rnd=chRandom(s);
 const kind=chPick(rnd,CH_KINDS),column=chPick(rnd,CH_SENSORS.filter(c=>c!==first.column));
 const size=chPick(rnd,CH_FAULTS[kind].sizes),start=CH_START_MIN+Math.floor(rnd()*(CH_START_MAX-CH_START_MIN+1));
 return {kind,column,size,start,seed:s};
}
// The first fault again, from the same record on, on another sensor: what a shared supply or logger does.
function chTwin(first,seed){
 const s=(seed^0x7f4a7c15)>>>0;
 return {...first,column:chPick(chRandom(s),CH_SENSORS.filter(c=>c!==first.column)),seed:s};
}
// Plant every fault of the round in turn; ``sds`` holds the reference sd of each fault's sensor.
function chPlant(header,rows,truths,sds){return truths.reduce((out,truth,i)=>chInject(header,out,truth,sds[i]),rows);}
const chNum=v=>{const x=Number(String(v).trim());return String(v).trim()!==''&&Number.isFinite(x)?x:null;};
function chSd(values){
 const xs=values.map(chNum).filter(v=>v!==null);
 if(xs.length<2)return 0;
 const m=xs.reduce((a,b)=>a+b,0)/xs.length;
 return Math.sqrt(xs.reduce((a,b)=>a+(b-m)**2,0)/(xs.length-1));
}
// Keep the decimals of the column (three in the example files) so the copy looks like the original.
const chFix=(v,digits)=>Number(v.toFixed(digits)).toString();
function chDigits(values){
 let d=0;for(const v of values){const s=String(v).trim(),i=s.indexOf('.');if(i>=0)d=Math.max(d,s.length-i-1);}
 return Math.min(d,6);
}
// rows: arrays of strings (header excluded). Records are counted from 1 like the result page; ``start`` is the first
// faulty record. ``refSd`` is the reference column's sample sd.
function chInject(header,rows,fault,refSd){
 const col=header.indexOf(fault.column);
 if(col<0)throw new Error('ch.err.column');
 const out=rows.map(r=>r.slice()),rnd=chRandom(fault.seed^0x5bd1e995),n=out.length,from=Math.max(0,Math.min(n-1,fault.start-1));
 const digits=chDigits(rows.map(r=>r[col])),value=i=>chNum(out[i][col]);
 const set=(i,v)=>{out[i][col]=chFix(v,digits);};
 const gauss=()=>{const u=Math.max(rnd(),1e-12),v=rnd();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);};
 const k=fault.kind,s=fault.size;
 if(k==='offset')for(let i=from;i<n;i++){const x=value(i);if(x!==null)set(i,x+s*refSd);}
 else if(k==='unit')for(let i=from;i<n;i++){const x=value(i);if(x!==null)set(i,x*s);}
 else if(k==='noise')for(let i=from;i<n;i++){const x=value(i);if(x!==null)set(i,x+Math.sqrt(s*s-1)*refSd*gauss());}
 else if(k==='stuck'){const x=value(from);for(let i=from;i<n;i++)set(i,x);}
 else if(k==='gap')for(let i=from;i<Math.min(n,from+s);i++)out[i][col]='';
 else if(k==='scattered'){const picks=chSample(rnd,n,s);for(const i of picks)out[i][col]='';}
 else if(k==='spike'){const picks=chSample(rnd,n,s);for(const i of picks){const x=value(i);if(x!==null)set(i,x+(rnd()<0.5?-1:1)*CH_SPIKE_SD*refSd);}}
 else if(k==='drift'){const len=n-from;for(let i=from;i<n;i++){const x=value(i);if(x!==null)set(i,x+s*refSd*(i-from+1)/len);}}
 else if(k==='intermittent'){for(let i=from;i<n;i++){const x=value(i);if(x!==null&&Math.floor((i-from)/CH_BLOCK)%2===0)set(i,x+s*refSd);}}
 else if(k==='replacement'){const xs=rows.map(r=>chNum(r[col])).filter(v=>v!==null),m=xs.reduce((a,b)=>a+b,0)/xs.length;
  for(let i=from;i<n;i++){const x=value(i);if(x!==null)set(i,m-refSd+s*(x-m));}}
 else if(k==='offset_spike'){for(let i=from;i<n;i++){const x=value(i);if(x!==null)set(i,x+s*refSd);}
  for(const i of chSample(rnd,n,CH_SPIKES)){const x=value(i);if(x!==null)set(i,x+(rnd()<0.5?-1:1)*CH_SPIKE_SD*refSd);}}
 else throw new Error('ch.err.kind');
 return out;
}
// ``count`` distinct record indexes, spread over the whole file, in order.
function chSample(rnd,n,count){
 const all=Array.from({length:n},(_,i)=>i);
 for(let i=n-1;i>0;i--){const j=Math.floor(rnd()*(i+1));[all[i],all[j]]=[all[j],all[i]];}
 return all.slice(0,Math.min(count,n)).sort((a,b)=>a-b);
}
const chCsv=(header,rows)=>[header.join(','),...rows.map(r=>r.join(','))].join('\n')+'\n';
function chRows(text){
 const lines=text.replace(/\r/g,'').split('\n').filter(l=>l.length);
 return {header:lines[0].split(',').map(x=>x.trim()),rows:lines.slice(1).map(l=>l.split(','))};
}

// What the analysis said about each sensor: the cards, the in-file findings and the strong change point evidence.
function chAnswer(r){
 const m=r.model,cols=new Map();
 const add=(column,what)=>{if(!column)return;if(!cols.has(column))cols.set(column,new Set());cols.get(column).add(what);};
 for(const f of m.findings){add(f.observation.column,f.observation.check);for(const a of f.also||[])add(f.observation.column,a);
  for(const hp of f.supported)add(f.observation.column,'mech:'+hp.mechanism);}
 for(const p of m.inFile)add(p.column,p.check);
 for(const seg of r.segments?.columns||[]){if(seg.change?.evidence==='strong')add(seg.column,'change');if(seg.drift?.evidence==='strong')add(seg.column,'drift');}
 return cols;
}
// The score of one round: four questions, each true, false or null (not asked for this kind of fault). ``planted``
// lists every sensor that got a fault this round; a sensor outside it counts as another sensor named.
function chScore(truth,r,planted=[truth.column]){
 const answer=chAnswer(r),said=answer.get(truth.column)||new Set(),spec=CH_FAULTS[truth.kind];
 const others=[...answer.keys()].filter(c=>!planted.includes(c));
 const found=said.size>0;
 const explained=spec.mechanism?said.has('mech:'+spec.mechanism):spec.any?spec.any.some(x=>said.has(x)):spec.all?spec.all.every(x=>said.has(x)):said.has(spec.check);
 const cp=(r.segments?.columns||[]).find(c=>c.column===truth.column)?.change;
 const place=spec.start?(cp&&cp.evidence==='strong'&&Number.isInteger(cp.record)?{at:cp.record,off:Math.abs(cp.record-truth.start)}:null):undefined;
 const start=place===undefined?null:!!place&&place.off<=CH_START_TOL;
 const items={found,sensor:found&&!others.length,explained:found&&explained,start};
 const asked=Object.values(items).filter(v=>v!==null);
 return {items,others,place:place||null,points:asked.filter(Boolean).length,of:asked.length,said:[...said].sort()};
}
// A two-fault round: found, right explanation and start are asked for each fault, "only the planted sensors" once.
function chScoreAll(truths,r){
 const planted=truths.map(x=>x.column),each=truths.map(x=>chScore(x,r,planted));
 const found=each.every(s=>s.items.found),sensor=found&&!each[0].others.length;
 const faults=each.map(s=>({items:{found:s.items.found,explained:s.items.explained,start:s.items.start},place:s.place,said:s.said}));
 const asked=faults.flatMap(f=>Object.values(f.items)).filter(v=>v!==null).concat([sensor]);
 return {faults,items:{found,sensor},others:each[0].others,points:asked.filter(Boolean).length,of:asked.length};
}
function chTally(rounds){
 const done=rounds.filter(x=>x.score);
 return {rounds:done.length,found:done.filter(x=>x.score.items.found).length,points:done.reduce((a,x)=>a+x.score.points,0),of:done.reduce((a,x)=>a+x.score.of,0)};
}

// ---------- page ----------
let chRound=null,chRounds=[],chInputs=null,chError='';
function chFields(){
 if(chInputs){chRelabel();return chInputs;}
 const kind=h('select',{id:'ch-kind'},['secret',...CH_KINDS].map(v=>h('option',{value:v,text:t('ch.kind.'+v)})));
 const column=h('select',{id:'ch-column'},['secret',...CH_SENSORS].map(v=>h('option',{value:v,text:v==='secret'?t('ch.secret'):v})));
 const size=h('select',{id:'ch-size'});
 const fill=()=>{const sizes=kind.value==='secret'?[]:CH_FAULTS[kind.value].sizes;
  size.replaceChildren(...['secret',...sizes].map(v=>h('option',{value:String(v),text:v==='secret'?t('ch.secret'):t('ch.size.'+kind.value,{n:N(v)})})));
  size.disabled=kind.value==='secret';};
 kind.onchange=fill;fill();
 const count=h('select',{id:'ch-count'},['1','2','same'].map(v=>h('option',{value:v,text:t('ch.count.'+v)})));
 chInputs={kind,column,size,count,fill};return chInputs;
}
function chRelabel(){
 const {kind,column,size,count}=chInputs;
 for(const o of kind.options)o.text=t('ch.kind.'+o.value);
 for(const o of count.options)o.text=t('ch.count.'+o.value);
 column.options[0].text=t('ch.secret');
 for(const o of size.options)o.text=o.value==='secret'?t('ch.secret'):t('ch.size.'+kind.value,{n:N(Number(o.value))});
}
async function chStart(){
 if(saBusy||!requireSession())return;
 const f=chFields(),seed=(Date.now()^Math.floor(Math.random()*4294967296))>>>0;
 const truth=chChoose({kind:f.kind.value,column:f.column.value,size:f.size.value},seed);
 const truths=f.count.value==='2'?[truth,chSecond(truth,seed)]:f.count.value==='same'?[truth,chTwin(truth,seed)]:[truth];
 chError='';
 let ref,file;
 try{
  const load=async name=>{const response=await fetch('/examples/'+name,{cache:'no-store'});if(!response.ok)throw new Error();return response.text();};
  const [refText,baseText]=await Promise.all([load('reference.csv'),load('healthy.csv')]);
  const refT=chRows(refText),base=chRows(baseText);
  const sds=truths.map(x=>chSd(refT.rows.map(r=>r[refT.header.indexOf(x.column)])));
  const n=chRounds.length+1,name='meydan_okuma_'+n+'.csv';
  ref=new File([refText],'reference.csv',{type:'text/csv'});
  file=new File([chCsv(base.header,chPlant(base.header,base.rows,truths,sds))],name,{type:'text/csv'});
  chRound={truth,truths,same:f.count.value==='same',name,revealed:false,score:null,kindChosen:f.kind.value!=='secret',columnChosen:f.column.value!=='secret'};
  chRounds.push(chRound);
 }catch{chError='ch.err.start';render();return;}
 saChanged();
 saRefs=[ref];saFile=file;saBatch=[];saRefSet=null;
 await saAnalyse([ref],file,SA_AS_OF,'challenge');
 if(saResult?.fileName===chRound.name)chRound.score=chRound.truths.length>1?chScoreAll(chRound.truths,saResult):chScore(chRound.truth,saResult);
 render();
}
const chMine=r=>!!r&&!!chRound&&r.example==='challenge'&&r.fileName===chRound.name&&!r.reopened;
function chReveal(){if(!chRound)return;chRound.revealed=true;render();document.getElementById('ch-result')?.focus();}
function chTruthText(truth){return t('ch.truth.'+truth.kind,{column:truth.column,n:N(truth.size),start:N(truth.start)});}
function chMark(v){return v===null?chip(t('ch.na'),'muted'):chip(t(v?'ch.yes':'ch.no'),v?'ok':'bad');}
function chPanel(){
 const f=chFields(),tally=chTally(chRounds);
 return h('section',{class:'panel ch-panel','aria-labelledby':'ch-title'},
  h('div',{class:'ch-head'},h('h2',{id:'ch-title',text:t('ch.title')}),chip(t('sa.example.synthetic'),'muted')),
  h('p',{class:'hint',text:t('ch.x')}),
  h('div',{class:'ch-fields'},
   h('div',{class:'bl-field'},h('label',{for:'ch-kind',text:t('ch.f.kind')}),f.kind),
   h('div',{class:'bl-field'},h('label',{for:'ch-column',text:t('ch.f.column')}),f.column),
   h('div',{class:'bl-field'},h('label',{for:'ch-size',text:t('ch.f.size')}),f.size),
   h('div',{class:'bl-field'},h('label',{for:'ch-count',text:t('ch.f.count')}),f.count),
   h('button',{type:'button',class:'primary ch-go',id:'ch-go',disabled:saBusy,onclick:chStart},saIcon('play'),h('span',{text:t('ch.go')}))),
  chError?h('p',{class:'hint bad',role:'alert',text:t(chError)}):null,
  tally.rounds?h('p',{class:'ch-tally',text:t('ch.tally',{rounds:N(tally.rounds),found:N(tally.found),points:N(tally.points),of:N(tally.of)})}):null);
}
function chResultPanel(r){
 if(!chMine(r)||!chRound.score)return null;
 const s=chRound.score,truth=chRound.truth;
 const said=[...chAnswer(r).keys()];
 const head=h('div',{class:'ch-head'},h('h2',{id:'ch-result',tabindex:'-1',text:t('ch.result.title')}),chip(t('ch.round',{n:N(chRounds.indexOf(chRound)+1)}),'info'));
 const answer=h('p',{text:said.length?t('ch.answer',{list:said.map(snName).join(', ')}):t('ch.answer.none')});
 if(!chRound.revealed)return h('section',{class:'panel ch-result'},head,answer,h('p',{class:'hint',text:t('ch.reveal.x')}),
  h('button',{type:'button',class:'primary',id:'ch-reveal',onclick:chReveal},h('span',{text:t('ch.reveal')})));
 const row=(key,v,note)=>h('li',{},chMark(v),h('span',{text:t('ch.q.'+key)}),note?h('small',{class:'hint',text:note}):null);
 const expect=x=>CH_FAULTS[x.kind].mechanism?t('ch.expect.mech',{m:t('hy.mech.'+CH_FAULTS[x.kind].mechanism)}):t('ch.expect.check.'+x.kind);
 const placeOf=(x,f)=>f.place?t('ch.place',{at:N(f.place.at),start:N(x.start),off:N(f.place.off)}):f.items.start===false?t('ch.place.none',{start:N(x.start)}):null;
 if(chRound.truths.length>1)return h('section',{class:'panel ch-result'},head,
  h('p',{class:'ch-truth'},h('strong',{text:t('ch.truth')}),' ',h('span',{text:chRound.truths.map(chTruthText).join(' · ')})),
  answer,
  ...chRound.truths.map((x,i)=>{const f=s.faults[i];
   return h('div',{class:'ch-fault'},h('h3',{text:t('ch.fault.n',{n:N(i+1),what:chTruthText(x)})}),
    h('ul',{class:'ch-score'},row('found',f.items.found),row('explained',f.items.explained,expect(x)),row('start',f.items.start,placeOf(x,f))));}),
  h('ul',{class:'ch-score'},row('sensors',s.items.sensor,s.others.length?t('ch.others',{list:s.others.map(snName).join(', ')}):null)),
  h('p',{class:'ch-points',text:t('ch.points',{points:N(s.points),of:N(s.of)})}),
  h('p',{class:'hint',text:t(chRound.same?'ch.honest.same':'ch.honest.two')}));
 const placeNote=s.place?t('ch.place',{at:N(s.place.at),start:N(truth.start),off:N(s.place.off)}):s.items.start===false?t('ch.place.none',{start:N(truth.start)}):null;
 return h('section',{class:'panel ch-result'},head,
  h('p',{class:'ch-truth'},h('strong',{text:t('ch.truth')}),' ',h('span',{text:chTruthText(truth)})),
  answer,
  h('ul',{class:'ch-score'},row('found',s.items.found),
   row('sensor',s.items.sensor,s.others.length?t('ch.others',{list:s.others.map(snName).join(', ')}):null),
   row('explained',s.items.explained,CH_FAULTS[truth.kind].mechanism?t('ch.expect.mech',{m:t('hy.mech.'+CH_FAULTS[truth.kind].mechanism)}):t('ch.expect.check.'+truth.kind)),
   row('start',s.items.start,placeNote)),
  h('p',{class:'ch-points',text:t('ch.points',{points:N(s.points),of:N(s.of)})}),
  h('p',{class:'hint',text:t('ch.honest')}));
}

if(typeof module!=='undefined')module.exports={CH_FAULTS,CH_KINDS,CH_SENSORS,CH_START_MIN,CH_START_MAX,CH_START_TOL,CH_SPIKE_SD,
 CH_BLOCK,CH_SPIKES,chRandom,chChoose,chSecond,chTwin,chPlant,chScoreAll,chSd,chInject,chSample,chCsv,chRows,chAnswer,chScore,chTally,chDigits};
