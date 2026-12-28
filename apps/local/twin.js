// SPDX-License-Identifier: Apache-2.0
// The sensor data twin (aegisflow_dr.twin): what the other sensors say each sensor should read, where the new file
// leaves that, which sensor it is, and a what-if over the levels the references showed. The engine did the learning
// and judging; this file only words it, draws it and multiplies a slope. A departure is evidence, not a verdict.
const TW_TONE={agrees:'ok',departs:'warn',not_judged:'info',no_twin:''};
// Three digits are plenty for a level or a gap; a large value keeps all of its whole digits.
const twNum=v=>{const a=Math.abs(v);return Number(v).toLocaleString(locale(),{maximumFractionDigits:a>=100?1:a>=1?2:4});};
// {status, key, params, list} of one sensor's sentence.
function twSentence(s,isolated=null){
 if(s.status==='no_twin')return {key:'tw.none.'+s.reason,params:{e:s.explained===null||s.explained===undefined?null:Math.max(0,Math.round(100*s.explained))}};
 const p={list:s.inputs,e:Math.round(100*s.explained)};
 if(s.status!=='departs')return {key:'tw.'+s.status,params:p};
 const d=s.departures[0],last=s.departures[s.departures.length-1];
 // A mean gap well below the size of the gaps says that the sensor swings around the expected value, not that it is offset.
 const steady=Math.abs(d.mean_gap)>=0.5*d.rms_gap;
 return {key:'tw.departs'+(steady?d.mean_gap>0?'.high':'.low':'')+(isolated&&isolated!==s.sensor?'.fed':''),
  params:{...p,from:d.first_record,to:last.last_record,gap:Math.abs(steady?d.mean_gap:d.rms_gap),rms:d.rms_gap,limit:s.limit}};
}
function twSentenceText({key,params}){
 const p={...params};
 if(p.list)p.list=p.list.map(snName).join(', ');
 for(const k of ['from','to','e'])if(typeof p[k]==='number')p[k]=N(p[k]);
 for(const k of ['gap','rms','limit'])if(typeof p[k]==='number')p[k]=twNum(p[k]);
 return t(key,p);
}
// The headline: one sensor singled out, a difference nobody can place, nothing to report, or nothing to compare with.
function twHead(twin){
 const departing=twin.sensors.filter(s=>s.status==='departs').map(s=>s.sensor);
 if(twin.isolated)return {key:'tw.head.isolated',tone:'warn',list:[twin.isolated]};
 if(departing.length)return {key:departing.length>1?'tw.head.unclear':'tw.head.single',tone:'warn',list:departing};
 if(twin.sensors.some(s=>s.status==='agrees'))return {key:'tw.head.agrees',tone:'ok',list:[]};
 return {key:twin.sensors.some(s=>s.status==='not_judged')?'tw.head.not_judged':'tw.head.none',tone:'info',list:[]};
}
// What the references showed for the other sensors while ``from`` was at ``level``. No answer outside the references.
function twWhatIf(twin,from,level){
 const by=Object.fromEntries(twin.sensors.map(s=>[s.sensor,s])),ref=by[from]?.reference;
 if(!ref||typeof level!=='number'||!Number.isFinite(level)||level<ref.min||level>ref.max)return null;
 const step=level-ref.mean;
 const others=twin.effects.filter(e=>e.from===from).map(e=>{
  const mean=by[e.to].reference.mean,ends=[mean+e.low*step,mean+e.high*step].sort((a,b)=>a-b);
  return {sensor:e.to,mean,expected:mean+e.slope*step,low:ends[0],high:ends[1]};});
 const shift=by[from].smallest_shift;
 return {step,others,unrelated:twin.sensors.filter(s=>s.sensor!==from&&!others.some(o=>o.sensor===s.sensor)).map(s=>s.sensor),
  smallest:shift??null,seen:typeof shift==='number'?Math.abs(step)>=shift:null};
}
// The stretches of points that have an expected value, for the band and the expected line.
function twRuns(points){
 const runs=[];let run=null;
 for(const p of points){if(p[2]===null){run=null;continue;}if(!run){run=[];runs.push(run);}run.push(p);}
 return runs;
}
let twSel=null,twFrom=null,twLevel=null,twFor=null,twChartId=0;
function twChart(s,records){
 const narrow=saNarrow(),W=narrow?380:720,H=narrow?220:230,l=narrow?46:60,rr=narrow?8:14,top=12,bottom=H-36;
 let lo=Infinity,hi=-Infinity;
 for(const [,m,e] of s.points)for(const v of [m,e===null?null:e-s.limit,e===null?null:e+s.limit])if(v!==null){lo=Math.min(lo,v);hi=Math.max(hi,v);}
 if(!Number.isFinite(lo))return null;
 if(lo===hi){lo-=1;hi+=1;}
 const x=i=>l+(records>1?(i-1)/(records-1):0.5)*(W-l-rr),y=v=>top+(hi-v)/(hi-lo)*(bottom-top),at=(i,v)=>x(i).toFixed(1)+' '+y(v).toFixed(1);
 const id='tw-ch-'+(++twChartId),svg=svgEl('svg',{viewBox:`0 0 ${W} ${H}`,class:'sa-chart'+(narrow?' narrow':''),role:'img','aria-labelledby':id});
 const title=svgEl('title',{id});title.textContent=t('tw.chart.label',{a:snName(s.sensor)});svg.append(title);
 for(const v of saTicks(lo,hi))svg.append(svgEl('line',{x1:l,x2:W-rr,y1:y(v),y2:y(v),class:'sa-grid'}),svgText(blNum(v),{x:l-8,y:y(v)+4,class:'sa-axis','text-anchor':'end'}));
 for(const d of s.departures)svg.append(svgEl('rect',{x:x(d.first_record),y:top,width:Math.max(2,x(d.last_record)-x(d.first_record)),height:bottom-top,class:'tw-depart'}));
 for(const run of twRuns(s.points)){
  svg.append(svgEl('path',{d:'M'+[...run.map(p=>at(p[0],p[2]+s.limit)),...[...run].reverse().map(p=>at(p[0],p[2]-s.limit))].join(' L')+' Z',class:'sa-band tw-band'}),
   svgEl('path',{d:'M'+run.map(p=>at(p[0],p[2])).join(' L'),class:'tw-line expected'}));}
 for(const run of twRuns(s.points.map(p=>[p[0],p[1],p[1]])))svg.append(svgEl('path',{d:'M'+run.map(p=>at(p[0],p[1])).join(' L'),class:'sa-line cur'}));
 svg.append(svgEl('line',{x1:l,x2:W-rr,y1:bottom,y2:bottom,class:'sa-axis-line'}),svgText('1',{x:l,y:H-8,class:'sa-axis','text-anchor':'start'}),
  svgText(N(records),{x:W-rr,y:H-8,class:'sa-axis','text-anchor':'end'}),svgText(t('sa.chart.x'),{x:(l+W-rr)/2,y:H-8,class:'sa-axis','text-anchor':'middle'}));
 const key=(cls,label)=>h('li',{},h('span',{class:'sa-key '+cls,'aria-hidden':'true'}),h('span',{text:t(label)}));
 const away=i=>s.departures.some(d=>i>=d.first_record&&i<=d.last_record);
 const tips=s.points.filter(p=>p[1]!==null).map(([i,m,e])=>({x:x(i),y:y(m),title:t('ct.record',{n:N(i)}),rows:[[t('tw.key.measured'),blNum(m)],
  [t('tw.key.expected'),e===null?t('ct.not_judged'):blNum(e)],...(e===null?[]:[[t('ct.diff'),(m>e?'+':'')+blNum(m-e)],[t('tw.key.band'),'± '+blNum(s.limit)]]),
  ...(away(i)?[[t('ct.state'),t('tw.key.departs')]]:[])]}));
 return h('figure',{class:'sa-figure'},ctChart(svg,tips),ctHint(),h('ul',{class:'sa-keys'},key('cur','tw.key.measured'),key('tw-expected','tw.key.expected'),key('band','tw.key.band'),
  s.departures.length?key('tw-depart','tw.key.departs'):null));
}
function twAnswer(twin){
 const got=twWhatIf(twin,twFrom,twLevel);
 if(!got)return h('div',{class:'tw-answer'});
 const own=twin.sensors.find(s=>s.sensor===twFrom),pct=own.reference.mean?100*got.step/Math.abs(own.reference.mean):null;
 return h('div',{class:'tw-answer','aria-live':'polite'},
  h('p',{},h('strong',{text:t('tw.if.level',{a:snName(twFrom),v:twNum(twLevel)})}),h('span',{text:' '+t(pct===null?'tw.if.step':'tw.if.step.pct',{d:(got.step>0?'+':'')+twNum(got.step),s:Math.round(pct||0)>0?'+':Math.round(pct||0)<0?'-':'',p:N(Math.abs(Math.round(pct||0)))})})),
  got.others.length?h('table',{class:'tw-table'},h('thead',{},h('tr',{},['tw.th.sensor','tw.th.usual','tw.th.expected','tw.th.range'].map(k=>h('th',{scope:'col',text:t(k)})))),
   h('tbody',{},got.others.map(o=>h('tr',{},h('th',{scope:'row',text:snName(o.sensor)}),h('td',{text:twNum(o.mean)}),h('td',{},h('strong',{text:twNum(o.expected)})),
    h('td',{text:`${twNum(o.low)} – ${twNum(o.high)}`}))))):h('p',{text:t('tw.if.nobody',{a:snName(twFrom)})}),
  got.others.length&&got.unrelated.length?h('p',{class:'hint',text:t('tw.if.unrelated',{list:got.unrelated.map(snName).join(', ')})}):null,
  got.seen===null?null:h('p',{class:'tw-alone',text:t(got.seen?'tw.if.alone.seen':'tw.if.alone.unseen',{a:snName(twFrom),d:twNum(got.smallest)})}));
}
function twWhatPanel(twin){
 const usable=twin.sensors.filter(s=>s.reference.max>s.reference.min);
 if(!twin.effects.length)return null;
 const own=usable.find(s=>s.sensor===twFrom)||usable.find(s=>twin.effects.some(e=>e.from===s.sensor));
 if(twFrom!==own.sensor||twLevel===null){twFrom=own.sensor;twLevel=(own.reference.mean+own.reference.max)/2;} // a level that asks something
 const {min,max}=own.reference;
 const box=h('div',{class:'tw-what'});
 const range=h('input',{type:'range',id:'tw-level',min:String(min),max:String(max),step:String((max-min)/200),value:String(twLevel),
  oninput:e=>{twLevel=Number(e.target.value);e.target.setAttribute('aria-valuetext',twNum(twLevel));box.querySelector('.tw-answer').replaceWith(twAnswer(twin));}});
 range.setAttribute('aria-valuetext',twNum(twLevel));
 box.append(h('h3',{text:t('tw.if.title')}),h('p',{class:'hint',text:t('tw.if.x')}),
  h('div',{class:'tw-form'},
   h('label',{class:'sn-rule-field'},h('span',{text:t('tw.if.sensor')}),h('select',{id:'tw-from',onchange:e=>{twFrom=e.target.value;twLevel=null;
     box.replaceWith(twWhatPanel(twin));document.getElementById('tw-from')?.focus();}},usable.map(s=>h('option',{value:s.sensor,text:snName(s.sensor),selected:s.sensor===twFrom||null})))),
   h('label',{class:'sn-rule-field tw-range'},h('span',{text:t('tw.if.range',{lo:twNum(min),hi:twNum(max)})}),range)),
  twAnswer(twin),h('p',{class:'hint',text:t('tw.if.cause')}));
 return box;
}
function twPanel(r){
 const twin=r?.twin;
 if(!twin||twin.sensors.length<2)return null;
 if(twFor!==r){twFor=r;twSel=twFrom=twLevel=null;}
 const head=twHead(twin),drawn=twin.sensors.filter(s=>s.points),usual=twin.isolated||head.list[0]||drawn[0]?.sensor;
 const chosen=drawn.find(s=>s.sensor===(twSel??usual))||drawn[0]||null;
 const panel=h('section',{class:'panel tw-panel','aria-labelledby':'tw-title'},
  h('div',{class:'ch-head'},h('h2',{id:'tw-title',text:t('tw.title')}),chip(t(head.key+'.chip',{list:head.list.map(snName).join(', ')}),head.tone)),
  h('p',{class:'hint',text:t('tw.x')}),
  h('p',{class:'tw-head',text:t(head.key,{list:head.list.map(snName).join(', ')})}),
  h('ul',{class:'tw-list'},twin.sensors.map(s=>h('li',{class:s.sensor===twin.isolated?'isolated':''},
   s.points?h('button',{type:'button',class:'tw-pick','aria-pressed':String(s===chosen),onclick:()=>{twSel=s.sensor;panel.replaceWith(twPanel(r));
     [...document.querySelectorAll('.tw-pick')].find(b=>b.dataset.sensor===s.sensor)?.focus();},'data-sensor':s.sensor,text:snName(s.sensor)}):h('span',{class:'tw-pick off',text:snName(s.sensor)}),
   chip(t('tw.state.'+s.status),TW_TONE[s.status]),h('span',{text:twSentenceText(twSentence(s,twin.isolated))})))),
  chosen?h('h3',{text:t('tw.chart.title',{a:snName(chosen.sensor)})}):null,chosen?twChart(chosen,twin.records):null,
  chosen&&chosen.judged<twin.records?h('p',{class:'hint',text:t('tw.open',{n:N(twin.records-chosen.judged),all:N(twin.records)})}):null,
  twWhatPanel(twin),
  twin.cut?h('p',{class:'hint',text:t('tw.cut',{n:N(twin.cut)})}):null);
 return panel;
}
if(typeof module!=='undefined')module.exports={TW_TONE,twNum,twSentence,twSentenceText,twHead,twWhatIf,twRuns};
