// SPDX-License-Identifier: Apache-2.0
// Two views over one analysis, drawn from what the analysis already measured:
//  * the relation map: sensors that move together in the reference files, and whether they still do in the new file
//    (Pearson correlation on the records where both have a number);
//  * the fault timeline: where in the new file each sensor's evidence starts (strong change points, the first record
//    of each in-file finding), and which sensor changed first.
// Neither view is a verdict: a broken relation or an early start is evidence to look at, like the other cards.
'use strict';

const NW_MAX=12,NW_LINK=0.5,NW_BREAK=0.3,NW_MIN_PAIRS=30,NW_EMPTY_RUN=8;
const NW_EVENT_CHECKS=['flatline','constant_column','empty_rate','outlier','level_shift'];

function nwPearson(xs,ys){
 let n=0,sx=0,sy=0;
 for(let i=0;i<xs.length;i++)if(xs[i]!==null&&ys[i]!==null){n++;sx+=xs[i];sy+=ys[i];}
 if(n<NW_MIN_PAIRS)return null;
 const mx=sx/n,my=sy/n;let sxy=0,sxx=0,syy=0;
 for(let i=0;i<xs.length;i++)if(xs[i]!==null&&ys[i]!==null){const a=xs[i]-mx,b=ys[i]-my;sxy+=a*b;sxx+=a*a;syy+=b*b;}
 return sxx>0&&syy>0?sxy/Math.sqrt(sxx*syy):null;
}
// Two sensors that wander on their own can look related by chance; such a relation cannot break.
const nwPair=(a,b)=>JSON.stringify([a,b].sort());
function nwUnsteady(relations){
 return new Set((relations?.insufficient||[]).filter(i=>i.reason==='unstable_in_references').map(i=>nwPair(i.a,i.b)));
}
// ``columns``: {name: [number|null, ...]} of one table. The reference correlation pools the reference files' records.
// ``unsteady``: pairs the engine found related overall but not in most windows of the references (nwUnsteady).
function nwCorrelations(names,refColumns,curColumns,unsteady=new Set()){
 const edges=[];
 for(let i=0;i<names.length;i++)for(let j=i+1;j<names.length;j++){
  const a=names[i],b=names[j];
  const refPairs=refColumns.map(t=>[t[a]||[],t[b]||[]]);
  const ref=nwPearson(refPairs.flatMap(p=>p[0]),refPairs.flatMap(p=>p[1])),cur=nwPearson(curColumns[a]||[],curColumns[b]||[]);
  if(ref===null&&cur===null)continue;
  if(Math.max(Math.abs(ref??0),Math.abs(cur??0))<NW_LINK)continue;
  const broken=ref!==null&&Math.abs(ref)>=NW_LINK&&(cur===null||Math.abs(cur-ref)>=NW_BREAK);
  const fresh=(ref===null||Math.abs(ref)<NW_LINK)&&cur!==null&&Math.abs(cur)>=NW_LINK;
  edges.push({a,b,ref:ref===null?null:Number(ref.toFixed(3)),cur:cur===null?null:Number(cur.toFixed(3)),state:broken?(unsteady.has(nwPair(a,b))?'loose':'broken'):fresh?'new':'kept'});
 }
 return edges;
}
// Per sensor: 'problem' (a definite card), 'change' (only changes to review) or 'ok', from the result model.
function nwStates(names,model,isChange){
 const state=Object.fromEntries(names.map(n=>[n,'ok']));
 for(const card of [...model.findings,...model.inFile]){
  const col=card.observation?.column||card.column;
  if(!(col in state))continue;
  if(!isChange(card))state[col]='problem';else if(state[col]==='ok')state[col]='change';
 }
 return state;
}
// Runs of at least NW_EMPTY_RUN empty readings in a row, as 1-based record ranges.
function nwEmptyRuns(values){
 const runs=[];let start=-1;
 for(let i=0;i<=values.length;i++){
  if(i<values.length&&values[i]===null){if(start<0)start=i;continue;}
  if(start>=0&&i-start>=NW_EMPTY_RUN)runs.push({from:start+1,to:i});
  start=-1;
 }
 return runs;
}
// The events of the timeline, ordered by record: strong change points, the first record of every in-file finding and
// every run of empty readings (a gap too short for the profile's empty-value finding still shows where it is).
function nwEvents(names,profile,segments,curColumns={}){
 const events=[],known=new Set(names);
 for(const name of names)for(const run of nwEmptyRuns(curColumns[name]||[]))
  events.push({column:name,record:run.from,last:run.to,count:run.to-run.from+1,kind:'empty_run'});
 for(const seg of segments?.columns||[]){
  if(!known.has(seg.column))continue;
  if(seg.change?.evidence==='strong'&&Number.isInteger(seg.change.record))events.push({column:seg.column,record:seg.change.record,kind:'change'});
 }
 for(const f of profile?.findings||[]){
  if(!known.has(f.column)||!NW_EVENT_CHECKS.includes(f.check))continue;
  const recs=(f.records||[]).filter(Number.isInteger);
  if(recs.length)events.push({column:f.column,record:Math.min(...recs),last:Math.max(...recs),count:f.count??recs.length,kind:f.check});
 }
 return events.sort((x,y)=>x.record-y.record||x.column.localeCompare(y.column)||x.kind.localeCompare(y.kind));
}
// The sensor whose evidence starts first, and the others in the order they follow, with the gap in records.
function nwOrder(events){
 const first=new Map();
 for(const e of events)if(!first.has(e.column))first.set(e.column,e);
 const list=[...first.values()];
 return list.map((e,i)=>({column:e.column,record:e.record,kind:e.kind,after:i?e.record-list[0].record:0}));
}
function nwModel({names,refColumns,curColumns,model,profile,segments,records,isChange,relations}){
 const shown=names.slice(0,NW_MAX);
 const events=nwEvents(shown,profile,segments,curColumns);
 return {names:shown,cut:names.length-shown.length,records,states:nwStates(shown,model,isChange),
  edges:nwCorrelations(shown,refColumns,curColumns,nwUnsteady(relations)),events,order:nwOrder(events)};
}

// ---------- drawing ----------
const NW_NS='http://www.w3.org/2000/svg';
function nwSvg(tag,attrs={},...kids){
 const el=document.createElementNS(NW_NS,tag);
 for(const [k,v] of Object.entries(attrs))if(v!==null&&v!==undefined)el.setAttribute(k,String(v));
 for(const kid of kids.flat())if(kid!==null&&kid!==undefined)el.append(kid);
 return el;
}
const nwR=v=>v===null?'—':Number(v).toLocaleString(locale(),{minimumFractionDigits:2,maximumFractionDigits:2});
// Where a line carries its label: the middle of an outer line; off the middle on a line across the map, where others cross.
function nwLabelAt(i,j,n){const d=Math.abs(i-j),step=Math.min(d,n-d);return n<4||step===1?0.5:0.4;}
// How many lines a sensor has on the map, and how many of them are broken.
function nwLinks(net,name){const own=net.edges.filter(e=>e.a===name||e.b===name);return [own.length,own.filter(e=>e.state==='broken').length];}
// What one mark of the timeline stands for; without an event the sensor's line says so.
function nwEventRows(e){
 if(!e)return [[t('ct.nw.sign'),t('ct.nw.sign.none')]];
 if(e.kind==='change')return [[t('ct.nw.sign'),t('ct.nw.change')],[t('ct.nw.starts'),t('ct.record',{n:N(e.record)})]];
 // A finding lists only its first records: when it counts more than it lists, only the start is certain.
 const where=e.count>e.last-e.record+1?[t('ct.nw.starts'),t('ct.record',{n:N(e.record)})]:[t('ct.nw.records'),e.last>e.record?N(e.record)+'–'+N(e.last):N(e.record)];
 return [[t('ct.nw.sign'),e.kind==='empty_run'?t('ct.nw.empty'):t('pf.check.'+e.kind)],where,[t('ct.count'),N(e.count)]];
}
function nwMap(net){
 const W=420,H=300,cx=W/2,cy=H/2,rad=Math.min(W,H)/2-48,n=net.names.length;
 const pos=Object.fromEntries(net.names.map((name,i)=>{const a=-Math.PI/2+2*Math.PI*i/n;return [name,[cx+rad*Math.cos(a),cy+rad*Math.sin(a)]];}));
 const items=[];
 // Every line has a wider unseen one under it, so the pointer does not have to hit a thin stroke.
 const lines=net.edges.map(e=>{const [x1,y1]=pos[e.a],[x2,y2]=pos[e.b],w=1+3*Math.abs(e.ref??e.cur);
  const el=nwSvg('g',{class:'nw-link'},nwSvg('line',{x1,y1,x2,y2,class:'nw-hit'}),nwSvg('line',{x1,y1,x2,y2,class:'nw-edge '+e.state,'stroke-width':w.toFixed(1)}));
  items.push({el,near:false,title:snName(e.a)+' – '+snName(e.b),rows:[[t('ct.nw.ref'),nwR(e.ref)],[t('ct.nw.cur'),nwR(e.cur)],[t('ct.state'),t('ct.nw.'+e.state)]]});
  return el;});
 const labels=net.edges.filter(e=>e.state!=='loose').map(e=>{const [x1,y1]=pos[e.a],[x2,y2]=pos[e.b],f=nwLabelAt(net.names.indexOf(e.a),net.names.indexOf(e.b),n);
  return nwSvg('text',{x:(x1+(x2-x1)*f).toFixed(1),y:(y1+(y2-y1)*f-4).toFixed(1),class:'nw-edge-label '+e.state,'text-anchor':'middle'},nwR(e.ref)+' → '+nwR(e.cur));});
 const nodes=net.names.map(name=>{const [x,y]=pos[name],[links,broken]=nwLinks(net,name),el=nwSvg('g',{class:'nw-node '+net.states[name]},nwSvg('circle',{cx:x.toFixed(1),cy:y.toFixed(1),r:9}),
   nwSvg('text',{x:x.toFixed(1),y:(y+(y<cy?-16:24)).toFixed(1),'text-anchor':'middle'},snName(name)));
  items.push({el,title:snName(name),rows:[[t('ct.state'),t('nw.state.'+net.states[name])],[t('ct.nw.links'),N(links)],[t('ct.nw.broken.n'),N(broken)]]});
  return el;});
 return ctMarks(nwSvg('svg',{viewBox:`0 0 ${W} ${H}`,class:'nw-map',role:'img','aria-label':t('nw.map.aria',{n:N(net.names.length),k:N(net.edges.length)})},lines,labels,nodes),items);
}
function nwTimeline(net){
 const W=760,left=120,right=20,row=30,top=12,H=top+row*net.names.length+28,span=Math.max(net.records,1);
 const x=r=>left+(W-left-right)*(r-1)/Math.max(span-1,1);
 const items=[],add=(el,name,e)=>{items.push({el,title:snName(name),rows:nwEventRows(e)});return el;};
 const rows=net.names.map((name,i)=>{const y=top+row*i+row/2;
  const mine=net.events.filter(e=>e.column===name);
  return nwSvg('g',{class:'nw-row'},
   nwSvg('text',{x:left-8,y:y+4,'text-anchor':'end',class:'nw-row-label'},snName(name)),
   mine.length?nwSvg('line',{x1:left,y1:y,x2:W-right,y2:y,class:'nw-track'}):add(nwSvg('line',{x1:left,y1:y,x2:W-right,y2:y,class:'nw-track'}),name,null),
   ...mine.map(e=>add(e.kind==='change'
    ?nwSvg('path',{d:`M${x(e.record).toFixed(1)} ${y-8} l6 -8 h-12 z`,class:'nw-mark change'})
    :nwSvg('rect',{x:x(e.record).toFixed(1),y:y-5,width:Math.max(3,x(e.last)-x(e.record)).toFixed(1),height:10,rx:2,class:'nw-mark '+e.kind}),name,e)));});
 const ticks=[1,Math.round(span/4),Math.round(span/2),Math.round(3*span/4),span].filter((v,i,a)=>v>=1&&a.indexOf(v)===i);
 const axis=nwSvg('g',{class:'nw-axis'},...ticks.map(v=>nwSvg('text',{x:x(v).toFixed(1),y:H-8,'text-anchor':'middle'},N(v))));
 return ctMarks(nwSvg('svg',{viewBox:`0 0 ${W} ${H}`,class:'nw-timeline',role:'img','aria-label':t('nw.tl.aria')},rows,axis),items);
}
// ---------- window evidence from the engine (aegisflow_dr.relations) ----------
// The map above compares whole files in the browser. The engine also cuts the files into rolling windows: a relation
// is broken only where it leaves everything the references showed, and it gets the records where that happened. A
// person's declared rules (sensor dictionary) are checked as such. Too little data is said, never counted as a finding.
const NW_CATEGORY_TONE={physical:'bad',temporal:'bad',relationship:'warn',declared_relationship:'warn'};
function nwRelItems(rel){
 if(!rel)return [];
 const out=[];
 (rel.findings||[]).forEach((f,index)=>{
  const start=out.length;
  if(f.category==='relationship')for(const i of f.intervals)out.push({category:f.category,key:'nw.rel.inferred',
   params:{a:f.a,b:f.b,from:i.first_record,to:i.last_record,cur:i.median_r,ref:f.reference.median_r,lo:f.reference.band[0],
    hi:f.reference.band[1],stab:Math.round(100*f.reference.stability)}});
  else if(f.category==='temporal'){const s=f.steps[0];out.push({category:f.category,key:'nw.rel.responds.'+f.sign,
   params:{a:f.sensor,b:f.other,n:f.broken,of:f.checked,from:s.record,rise:f.rise,ch:f.change,w:f.within,moved:s.moved},
   notes:[s.delay===null?{key:'nw.rel.never',params:{}}:{key:'nw.rel.late',params:{n:s.delay}},
    ...(f.references_broken>0?[{key:'nw.rel.refs.steps',params:{n:f.references_broken}}]:[])]});}
  // The mode of an at_most rule is part of its sentence; the other rules get it around theirs.
  else if(f.category==='physical'&&(f.kind==='range'||f.kind==='rate'||f.when?.settle||f.when?.below!==undefined))out.push({category:f.category,
   key:'nw.rel.'+f.kind,when:f.when,range:f.kind==='range'?{min:f.min,max:f.max}:null,
   params:{a:f.sensor,b:f.other,tol:f.tolerance,max:f.max_change,n:f.broken,of:f.checked,from:f.first_record,to:f.last_record,ex:f.largest_excess},
   note:f.references_broken>0?{key:'nw.rel.refs.broken',params:{n:f.references_broken}}:null});
  else if(f.category==='physical')out.push({category:f.category,key:f.when?'nw.rel.at_most.when':'nw.rel.at_most',
   params:{a:f.sensor,b:f.other,tol:f.tolerance,n:f.broken,of:f.checked,from:f.first_record,to:f.last_record,ex:f.largest_excess,
    c:f.when?.column,v:f.when?.above},note:f.references_broken>0?{key:'nw.rel.refs.broken',params:{n:f.references_broken}}:null});
  else for(const i of f.intervals)out.push({category:f.category,key:'nw.rel.moves.'+f.sign,
   params:{a:f.sensor,b:f.other,from:i.first_record,to:i.last_record,cur:i.median_r},
   note:f.references_agree===false?{key:'nw.rel.refs.disagree',params:{}}:null});
  // What the single-sensor checks say about the two sensors, once per finding (on its first item).
  if(out[start])out[start].attribution=rel.attribution?.[index]||null;
 });
 for(const s of rel.insufficient||[])out.push({category:'insufficient',key:'nw.rel.short.'+(s.b??s.other?'':'alone.')+s.reason,
  params:{a:s.a??s.sensor,b:s.b??s.other??null,stab:typeof s.stability==='number'?Math.round(100*s.stability):null}});
 return out;
}
function nwRelText(item){
 const p={...item.params};
 for(const k of ['a','b','c'])if(typeof p[k]==='string')p[k]=snName(p[k]);
 for(const k of ['cur','ref','lo','hi'])if(k in p)p[k]=nwR(p[k]);
 for(const k of ['from','to','n','of','stab'])if(typeof p[k]==='number')p[k]=N(p[k]);
 for(const k of ['tol','ex','v','max','rise','ch','w','moved'])if(typeof p[k]==='number')p[k]=N(p[k]);
 if(item.range)p.lim=snRangeText(p.a,item.range);
 const text=item.when?t('nw.rel.mode',{mode:snWhenText('',item.when).trim(),text:t(item.key,p)}):t(item.key,p);
 return [text,...[item.note,...(item.notes||[])].filter(Boolean).map(note=>t(note.key,note.params&&{n:N(note.params.n??0)}))].join(' ');
}
// The link of a finding to the single-sensor checks (aegisflow_dr.relations.attribute): a supported mechanism on one
// of the two sensors, a single-sensor finding without one, or nothing on either sensor.
function nwAttText(att,odd=null){
 if(!att)return null;
 if(att.status==='sensor')return t(att.sensors.length>1?'nw.att.sensors':'nw.att.sensor',
  {list:att.sensors.map(s=>`${snName(s.sensor)}: ${s.mechanisms.map(m=>t('hy.mech.'+m)).join(', ')}`).join('; ')});
 // The data twin can single out one of the two where the single-sensor checks cannot.
 if(odd&&(att.a===odd||att.b===odd))return t('nw.att.twin',{a:snName(odd)});
 if(att.status==='flagged')return t('nw.att.flagged',{list:att.flagged.map(snName).join(', ')});
 return t(att.category==='relationship'?'nw.att.between':att.b===null?'nw.att.alone.rule':'nw.att.between.rule');
}
function nwEvidence(rel,odd=null){
 const items=nwRelItems(rel);
 if(!rel||!rel.edges)return null;
 const found=items.filter(i=>i.category!=='insufficient'),short=items.filter(i=>i.category==='insufficient');
 const declared=rel.declared??rel.edges.filter(e=>e.source==='declared').length,watched=rel.edges.filter(e=>e.source==='inferred'&&e.watched).length;
 return h('div',{class:'nw-evidence'},
  h('h3',{text:t('nw.rel.title')}),
  h('p',{class:'hint',text:t('nw.rel.x',{w:N(rel.rules.window),k:N(watched),d:N(declared)})}),
  found.length?h('ul',{class:'nw-rel-list'},found.map(i=>{const why=nwAttText(i.attribution,odd);
   return h('li',{},chip(t('nw.rel.cat.'+i.category),NW_CATEGORY_TONE[i.category]),h('span',{text:nwRelText(i)}),
    why?h('p',{class:'nw-att '+i.attribution.status,text:why}):null);})):h('p',{text:t(watched||declared?'nw.rel.none':'nw.rel.nothing')}),
  short.length?h('details',{class:'nw-rel-short'},h('summary',{text:t('nw.rel.short',{n:N(short.length)})}),
   h('ul',{},short.map(i=>h('li',{text:nwRelText(i)})))):null,
  h('p',{class:'hint',text:t('nw.rel.cause')}));
}

function nwPanel(r){
 const net=r?.net;
 if(!net||net.names.length<2)return null;
 const broken=net.edges.filter(e=>e.state==='broken'),order=net.order;
 const orderText=order.length?t(order.length>1?'nw.first.more':'nw.first',{column:snName(order[0].column),n:N(order[0].record),
  rest:order.slice(1).map(o=>t('nw.after',{column:snName(o.column),k:N(o.after)})).join(', ')}):t('nw.first.none');
 return h('section',{class:'panel nw-panel','aria-labelledby':'nw-title'},
  h('div',{class:'ch-head'},h('h2',{id:'nw-title',text:t('nw.title')}),
   broken.length?chip(t('nw.broken.chip',{n:N(broken.length)}),'warn'):chip(t('nw.kept.chip'),'ok')),
  h('p',{class:'hint',text:t('nw.x')}),
  h('div',{class:'nw-grid'},
   h('figure',{class:'nw-fig'},nwMap(net),h('figcaption',{class:'hint',text:net.edges.length?t('nw.map.cap'):t('nw.map.none')}),
    ctHint('ct.hint.marks'),h('ul',{class:'nw-key'},['kept','broken','new',...(net.edges.some(e=>e.state==='loose')?['loose']:[])].map(s=>h('li',{},h('span',{class:'nw-key-line '+s,'aria-hidden':'true'}),h('span',{text:t('nw.key.'+s)}))))),
   h('figure',{class:'nw-fig'},nwTimeline(net),h('figcaption',{},h('strong',{text:orderText})),
    h('p',{class:'hint',text:t('nw.tl.cap')}))),
  broken.length?h('ul',{class:'nw-broken'},broken.map(e=>h('li',{text:t('nw.broken',{a:snName(e.a),b:snName(e.b),ref:nwR(e.ref),cur:nwR(e.cur)})}))):null,
  net.cut?h('p',{class:'hint',text:t('nw.cut',{n:N(net.cut)})}):null,
  nwEvidence(r.relations,r.twin?.isolated));
}

if(typeof module!=='undefined')module.exports={nwRelItems,nwRelText,nwAttText,NW_CATEGORY_TONE,NW_MAX,NW_LINK,NW_BREAK,NW_MIN_PAIRS,NW_EMPTY_RUN,NW_EVENT_CHECKS,nwPearson,nwEmptyRuns,nwCorrelations,nwLabelAt,nwUnsteady,nwStates,nwEvents,nwOrder,nwModel,nwLinks,nwEventRows};
