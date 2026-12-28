// SPDX-License-Identifier: Apache-2.0
// Context profiles (aegisflow_dr.profiles): what a sensor usually reads at this hour, weekday, month or operating mode,
// and whether the new file keeps to it. The engine learned and judged; this file only words it and draws the levels.
// Shown beside the fixed comparison, never instead of it. A departure is evidence, not a verdict.
const CX_TONE={agrees:'ok',departs:'warn',not_judged:'info'};
const cxIsMode=c=>c.startsWith('mode:');
const cxAnd=list=>list.length<2?list.join(''):t('cx.and',{a:list.slice(0,-1).join(', '),b:list[list.length-1]});
const cxContext=c=>cxIsMode(c)?t('cx.by.mode',{c:snName(c.slice(5))}):t('cx.by.'+c);
// 1 January 2024 was a Monday, and the engine counts weekdays from Monday = 0.
function cxSlot(context,slot,long=false){
 if(cxIsMode(context))return String(slot);
 if(context==='hour')return String(slot).padStart(2,'0')+(long?':00':'');
 const date=context==='weekday'?new Date(Date.UTC(2024,0,1+slot)):new Date(Date.UTC(2024,slot-1,1));
 return date.toLocaleDateString(locale(),{[context==='weekday'?'weekday':'month']:long?'long':'short',timeZone:'UTC'});
}
const cxWith=p=>p.sensors.filter(s=>s.contexts);
// {key, params} of one sensor's sentence.
function cxSentence(s){
 const by=cxAnd(s.contexts.map(cxContext));
 if(s.status!=='departs')return {key:'cx.'+s.status,params:{by}};
 const d=[...s.departures].sort((a,b)=>Math.abs(b.gap)-Math.abs(a.gap))[0];
 return {key:d.gap>0?'cx.departs.high':'cx.departs.low',params:{by,from:N(d.first_record),to:N(d.last_record),gap:twNum(Math.abs(d.gap)),limit:twNum(s.limit)}};
}
// What the new file holds that the references do not show often enough, e.g. a weekend; null when there is nothing.
function cxUnseen(s){
 const parts=Object.entries(s.unseen).flatMap(([context,slots])=>slots.map(slot=>(cxIsMode(context)?snName(context.slice(5))+' = ':'')+cxSlot(context,slot,true)));
 return parts.length?t('cx.unseen',{list:parts.join(', ')}):null;
}
function cxHead(p){
 const withProfile=cxWith(p),departs=withProfile.filter(s=>s.status==='departs').map(s=>s.sensor);
 if(departs.length)return {key:'cx.head.departs',tone:'warn',list:departs};
 if(withProfile.some(s=>s.status==='agrees'))return {key:'cx.head.agrees',tone:'ok',list:[]};
 return {key:'cx.head.not_judged',tone:'info',list:[]};
}
let cxSel=null,cxFor=null,cxChartId=0;
function cxChart(s){
 const context=s.contexts[0],slots=s.slots,narrow=saNarrow(),W=narrow?380:720,H=narrow?220:230,l=narrow?46:60,rr=narrow?8:14,top=12,bottom=H-36;
 const all=slots.flatMap(x=>[x.low,x.high,x.now]).filter(v=>v!==null);
 let lo=Math.min(...all),hi=Math.max(...all);
 if(lo===hi){lo-=1;hi+=1;}
 const wide=(W-l-rr)/slots.length,mid=i=>l+(i+0.5)*wide,y=v=>top+(hi-v)/(hi-lo)*(bottom-top),half=Math.min(26,wide*0.36);
 const id='cx-ch-'+(++cxChartId),svg=svgEl('svg',{viewBox:`0 0 ${W} ${H}`,class:'sa-chart'+(narrow?' narrow':''),role:'img','aria-labelledby':id});
 const title=svgEl('title',{id});title.textContent=t('cx.chart.label',{a:snName(s.sensor),by:cxContext(context)});svg.append(title);
 for(const v of saTicks(lo,hi))svg.append(svgEl('line',{x1:l,x2:W-rr,y1:y(v),y2:y(v),class:'sa-grid'}),svgText(blNum(v),{x:l-8,y:y(v)+4,class:'sa-axis','text-anchor':'end'}));
 const every=Math.ceil(slots.length/(narrow?6:12));
 slots.forEach((x,i)=>{
  if(x.median!==null)svg.append(svgEl('rect',{x:mid(i)-half,y:y(x.high),width:2*half,height:Math.max(2,y(x.low)-y(x.high)),class:'sa-band cx-usual'}),
   svgEl('line',{x1:mid(i)-half,x2:mid(i)+half,y1:y(x.median),y2:y(x.median),class:'cx-mid'}));
  if(x.now!==null)svg.append(svgEl('circle',{cx:mid(i),cy:y(x.now),r:narrow?3:4,class:'cx-now'}));
  if(i%every===0)svg.append(svgText(cxSlot(context,x.slot),{x:mid(i),y:H-14,class:'sa-axis','text-anchor':'middle'}));});
 svg.append(svgEl('line',{x1:l,x2:W-rr,y1:bottom,y2:bottom,class:'sa-axis-line'}));
 const key=(cls,label)=>h('li',{},h('span',{class:'sa-key '+cls,'aria-hidden':'true'}),h('span',{text:t(label)}));
 const tips=slots.map((x,i)=>({x:mid(i),y:y(x.now??x.median??lo),title:cxSlot(context,x.slot,true),has:x.now!==null||x.median!==null,
  rows:[[t('cx.key.now'),blNum(x.now)],[t('cx.key.mid'),blNum(x.median)],...(x.median===null?[]:[[t('cx.key.usual'),blNum(x.low)+' … '+blNum(x.high)]])]})).filter(p=>p.has);
 return h('figure',{class:'sa-figure'},ctChart(svg,tips),ctHint(),h('ul',{class:'sa-keys'},key('band','cx.key.usual'),key('cx-mid','cx.key.mid'),key('cx-now','cx.key.now')));
}
// No panel when no sensor follows a context: there is nothing to say then.
function cxPanel(r){
 const p=r?.profiles;
 if(!p||!cxWith(p).length)return null;
 if(cxFor!==r){cxFor=r;cxSel=null;}
 const own=cxWith(p),head=cxHead(p),chosen=own.find(s=>s.sensor===(cxSel??head.list[0]))||own[0],rest=p.sensors.filter(s=>!s.contexts).map(s=>snName(s.sensor));
 const panel=h('section',{class:'panel tw-panel cx-panel','aria-labelledby':'cx-title'},
  h('div',{class:'ch-head'},h('h2',{id:'cx-title',text:t('cx.title')}),chip(t(head.key+'.chip',{list:head.list.map(snName).join(', ')}),head.tone)),
  h('p',{class:'hint',text:t('cx.x')}),
  h('p',{class:'tw-head',text:t(head.key,{list:head.list.map(snName).join(', ')})}),
  h('ul',{class:'tw-list'},own.map(s=>h('li',{class:s.status==='departs'?'isolated':''},
   h('button',{type:'button',class:'tw-pick cx-pick','aria-pressed':String(s===chosen),'data-sensor':s.sensor,text:snName(s.sensor),onclick:()=>{cxSel=s.sensor;panel.replaceWith(cxPanel(r));
     [...document.querySelectorAll('.cx-pick')].find(b=>b.dataset.sensor===s.sensor)?.focus();}}),
   chip(t('cx.state.'+s.status),CX_TONE[s.status]),h('span',{text:[t(cxSentence(s).key,cxSentence(s).params),cxUnseen(s)].filter(Boolean).join(' ')})))),
  h('h3',{text:t('cx.chart.title',{a:snName(chosen.sensor),by:cxContext(chosen.contexts[0])})}),cxChart(chosen),
  chosen.contexts.length>1?h('p',{class:'hint',text:t('cx.second',{by:cxContext(chosen.contexts[1])})}):null,
  rest.length?h('p',{class:'hint',text:t('cx.rest',{list:rest.join(', ')})}):null);
 return panel;
}
if(typeof module!=='undefined')module.exports={CX_TONE,cxAnd,cxContext,cxSlot,cxSentence,cxUnseen,cxHead};
