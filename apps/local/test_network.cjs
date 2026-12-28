// SPDX-License-Identifier: Apache-2.0
// The relation map and fault timeline: correlations, broken relations, sensor states, events and their order.
const assert=require('node:assert/strict');
const W=require('./network.js');

// ---------- correlation ----------
const line=Array.from({length:100},(_,i)=>i);
assert.ok(Math.abs(W.nwPearson(line,line.map(v=>2*v+1))-1)<1e-12);
assert.ok(Math.abs(W.nwPearson(line,line.map(v=>-v))+1)<1e-12);
assert.equal(W.nwPearson(line.slice(0,W.NW_MIN_PAIRS-1),line.slice(0,W.NW_MIN_PAIRS-1)),null,'too few pairs');
assert.equal(W.nwPearson(line,line.map(()=>5)),null,'a constant series has no correlation');
assert.ok(Math.abs(W.nwPearson([...line,null],[...line,7])-1)<1e-12,'records with an empty value are left out');

// ---------- relations ----------
const noise=i=>Math.sin(i*12.9898)*43758.5453%1;
const a=line.map(i=>Math.sin(i/5)),b=a.map((v,i)=>v+0.1*noise(i)),c=line.map(i=>noise(i*7+3));
const ref={a,b,c};
{const edges=W.nwCorrelations(['a','b','c'],[ref],{a,b,c});
 assert.equal(edges.length,1);assert.equal(edges[0].a,'a');assert.equal(edges[0].b,'b');assert.equal(edges[0].state,'kept');
 assert.ok(edges[0].ref>0.9&&edges[0].cur>0.9);}
{const lagged=[...b.slice(15),...b.slice(0,15)];
 const [edge]=W.nwCorrelations(['a','b'],[ref],{a,b:lagged});assert.equal(edge.state,'broken');assert.ok(edge.ref-edge.cur>=W.NW_BREAK);}
{const [edge]=W.nwCorrelations(['a','b'],[ref],{a,b:b.map(()=>null)});assert.equal(edge.state,'broken','a sensor that went empty breaks the relation');assert.equal(edge.cur,null);}
{const [edge]=W.nwCorrelations(['a','c'],[ref],{a,c:a.map(v=>v*3)});assert.equal(edge.state,'new');}
assert.deepEqual(W.nwCorrelations(['a','x'],[ref],{a}),[],'a sensor with no values has no relation');
{const half=(xs,k)=>xs.slice(0,k);
 const [edge]=W.nwCorrelations(['a','b'],[{a:half(a,50),b:half(b,50)},{a:a.slice(50),b:b.slice(50)}],{a,b});assert.equal(edge.state,'kept','reference files are pooled');}

{// A relation that is not steady in the references cannot break (two wandering sensors look related by chance).
 const relations={insufficient:[{a:'b',b:'a',reason:'unstable_in_references',stability:0.6},{a:'a',b:'c',reason:'no_window'},{kind:'at_most',sensor:'a',other:'x',reason:'missing_sensor'}]};
 const unsteady=W.nwUnsteady(relations),flipped=b.map(v=>-v);
 assert.equal(unsteady.size,1);
 assert.equal(W.nwCorrelations(['a','b'],[ref],{a,b:flipped})[0].state,'broken');
 assert.equal(W.nwCorrelations(['a','b'],[ref],{a,b:flipped},unsteady)[0].state,'loose');
 assert.equal(W.nwCorrelations(['a','b'],[ref],{a,b},unsteady)[0].state,'kept');
 assert.equal(W.nwUnsteady(null).size,0,'an older server without the record');
 const isChange=()=>false,m=W.nwModel({names:['a','b'],refColumns:[ref],curColumns:{a,b:flipped},model:{findings:[],inFile:[]},profile:null,segments:null,records:100,isChange,relations});
 assert.equal(m.edges[0].state,'loose');}

// Two lines that cross in the middle of the map do not write over each other.
assert.deepEqual([[0,1,4],[0,3,4],[0,2,4],[1,3,4],[0,2,3]].map(a=>W.nwLabelAt(...a)),[0.5,0.5,0.4,0.4,0.5]);

// ---------- states, events and order ----------
const isChange=card=>card.change===true;
const model={findings:[{observation:{column:'a',check:'distribution_shift'},change:true},{observation:{column:'b',check:'empty_rate_change'}}],
 inFile:[{column:'a',check:'outlier',change:true},{column:'zz',check:'outlier'}]};
assert.deepEqual(W.nwStates(['a','b','c'],model,isChange),{a:'change',b:'problem',c:'ok'});
assert.deepEqual(W.nwStates(['a'],{findings:[],inFile:[{column:'a',check:'outlier',change:true},{column:'a',check:'flatline'}]},isChange),{a:'problem'});
const profile={findings:[{check:'flatline',column:'b',records:[240,241,242,260],count:21},{check:'outlier',column:'a',records:[],count:0},
 {check:'duplicate_rows',column:'a',records:[5]},{check:'level_shift',column:'zz',records:[3]},{check:'empty_rate',column:'c',records:[300,301]}]};
const segments={columns:[{column:'a',change:{evidence:'strong',record:201}},{column:'b',change:{evidence:'weak',record:100}},{column:'c',change:null},
 {column:'zz',change:{evidence:'strong',record:2}}]};
{const ev=W.nwEvents(['a','b','c'],profile,segments);
 assert.deepEqual(ev.map(e=>[e.column,e.record,e.kind]),[['a',201,'change'],['b',240,'flatline'],['c',300,'empty_rate']]);
 assert.equal(ev[1].last,260);assert.equal(ev[1].count,21);
 assert.deepEqual(W.nwOrder(ev),[{column:'a',record:201,kind:'change',after:0},{column:'b',record:240,kind:'flatline',after:39},{column:'c',record:300,kind:'empty_rate',after:99}]);}
assert.deepEqual(W.nwEvents(['a'],null,null),[]);assert.deepEqual(W.nwOrder([]),[]);
{const ev=W.nwEvents(['a','b'],{findings:[{check:'outlier',column:'b',records:[50]},{check:'level_shift',column:'a',records:[50]}]},null);
 assert.deepEqual(ev.map(e=>e.column+e.kind),['alevel_shift','boutlier'],'ties sort by sensor, then kind');}
// ---------- empty runs ----------
{const v=Array.from({length:60},(_,i)=>(i>=10&&i<18)||(i>=30&&i<37)||i>=52?null:i);
 assert.deepEqual(W.nwEmptyRuns(v),[{from:11,to:18},{from:53,to:60}],'runs of 8 or more, also at the end; 7 is too short');
 assert.deepEqual(W.nwEmptyRuns([]),[]);
 const ev=W.nwEvents(['a','b'],null,null,{a:v,b:[1,2]});
 assert.deepEqual(ev.map(e=>[e.column,e.record,e.last,e.count,e.kind]),[['a',11,18,8,'empty_run'],['a',53,60,8,'empty_run']]);}
// ---------- the whole model ----------
{const names=Array.from({length:14},(_,i)=>'s'+i);
 const m=W.nwModel({names,refColumns:[{}],curColumns:{},model:{findings:[],inFile:[]},profile:null,segments:null,records:400,isChange});
 assert.equal(m.names.length,W.NW_MAX);assert.equal(m.cut,2);assert.equal(m.records,400);assert.deepEqual(m.edges,[]);assert.deepEqual(m.order,[]);}
{const m=W.nwModel({names:['a','b','c'],refColumns:[ref],curColumns:{a,b,c},model,profile,segments,records:100,isChange});
 assert.equal(m.edges.length,1);assert.equal(m.order[0].column,'a');assert.equal(m.states.b,'problem');assert.equal(m.cut,0);}
console.log('relation map and fault timeline verified.');

// ---------- window evidence from the engine ----------
{
 assert.deepEqual(W.nwRelItems(null),[]);
 const rel={edges:[],rules:{window:60},findings:[
  {category:'relationship',a:'t',b:'p',reference:{median_r:0.99,band:[0.98,0.995],stability:1},intervals:[{first_record:181,last_record:400,median_r:0.1},{first_record:20,last_record:90,median_r:0.2}]},
  {category:'physical',sensor:'s',other:'r',tolerance:0.5,checked:350,broken:5,first_record:101,last_record:105,largest_excess:1.5,when:{column:'pump',above:0},references_broken:3},
  {category:'physical',sensor:'s',other:'r',tolerance:0,checked:400,broken:1,first_record:9,last_record:9,largest_excess:2,references_broken:null},
  {category:'declared_relationship',sensor:'t',other:'p',sign:'negative',intervals:[{first_record:1,last_record:400,median_r:0.99}],references_agree:false}],
  insufficient:[{a:'t',b:'f',source:'inferred',reason:'unstable_in_references',stability:0.42},{kind:'at_most',sensor:'s',other:'x',reason:'missing_sensor'}]};
 const items=W.nwRelItems(rel);
 assert.deepEqual(items.map(i=>[i.category,i.key]),[['relationship','nw.rel.inferred'],['relationship','nw.rel.inferred'],
  ['physical','nw.rel.at_most.when'],['physical','nw.rel.at_most'],['declared_relationship','nw.rel.moves.negative'],
  ['insufficient','nw.rel.short.unstable_in_references'],['insufficient','nw.rel.short.missing_sensor']]);
 assert.deepEqual([items[0].params.from,items[0].params.to,items[0].params.stab],[181,400,100]);
 assert.deepEqual(items[2].note,{key:'nw.rel.refs.broken',params:{n:3}});
 assert.equal(items[3].note,null,'references without the sensors say nothing');
 assert.deepEqual(items[4].note,{key:'nw.rel.refs.disagree',params:{}});
 assert.deepEqual([items[5].params.a,items[5].params.b,items[5].params.stab],['t','f',42]);
 assert.deepEqual([items[6].params.a,items[6].params.b,items[6].params.stab],['s','x',null]);
 assert.deepEqual(W.NW_CATEGORY_TONE,{physical:'bad',temporal:'bad',relationship:'warn',declared_relationship:'warn'});
 assert.ok(items.every(i=>i.attribution===undefined||i.attribution===null),'no attribution without the engine\'s list');
 // The attribution is attached once per finding, to its first item.
 const att=[{status:'sensor',sensors:[{sensor:'p',mechanisms:['noise_increase']}],flagged:[]},{status:'flagged',sensors:[],flagged:['r']},
  {status:'between',category:'physical',sensors:[],flagged:[]},{status:'sensor',sensors:[{sensor:'t',mechanisms:['unit_change']},{sensor:'p',mechanisms:['stuck_sensor','noise_increase']}],flagged:[]}];
 const linked=W.nwRelItems({...rel,attribution:att});
 assert.deepEqual(linked.map(i=>i.attribution?.status??null),['sensor',null,'flagged','between','sensor',null,null]);
 global.snName=x=>x;global.language='tr';const {t}=require('./strings.js');global.t=t;
 assert.equal(W.nwAttText(null),null);
 assert.equal(W.nwAttText(att[0]),t('nw.att.sensor',{list:'p: '+t('hy.mech.noise_increase')}));
 assert.equal(W.nwAttText(att[3]),t('nw.att.sensors',{list:'t: '+t('hy.mech.unit_change')+'; p: '+t('hy.mech.stuck_sensor')+', '+t('hy.mech.noise_increase')}));
 assert.equal(W.nwAttText(att[1]),t('nw.att.flagged',{list:'r'}));
 assert.equal(W.nwAttText(att[2]),t('nw.att.between.rule'),'a broken rule points to the rule first');
 assert.equal(W.nwAttText({status:'between',category:'relationship',sensors:[],flagged:[]}),t('nw.att.between'));
 // Every key the list can use exists in both languages.
 const {STRINGS}=require('./strings.js');
 for(const key of ['nw.att.sensor','nw.att.sensors','nw.att.flagged','nw.att.between','nw.att.between.rule','nw.rel.inferred','nw.rel.at_most','nw.rel.at_most.when','nw.rel.moves.positive','nw.rel.moves.negative','nw.rel.refs.broken',
  'nw.rel.refs.disagree',...['unstable_in_references','no_window','missing_sensor','no_record_in_condition'].map(r=>'nw.rel.short.'+r),
  ...['relationship','physical','declared_relationship','insufficient'].map(c=>'nw.rel.cat.'+c).filter(k=>!k.endsWith('insufficient'))])
  assert.ok(STRINGS[key]&&STRINGS[key].length===2,key);
 // Process rules on one sensor, with an operating mode, and a response that came late or never.
 Object.assign(global,{N:v=>String(v).replace('.',','),snRangeText:(a,{min,max})=>(min===undefined?'':N(min)+' ≤ ')+a+(max===undefined?'':' ≤ '+N(max)),
  snWhenText:(text,w)=>t('sn.rule.when.'+(w.below===undefined?'above':'below')+(w.settle?'.settle':''),{text,c:w.column,v:N(w.below??w.above),n:N(w.settle??0)})});
 const mode={column:'pump',below:0.5,settle:6},base={checked:90,broken:4,first_record:12,last_record:40,largest_excess:1.2,references_broken:0};
 const own=W.nwRelItems({findings:[{...base,category:'physical',kind:'range',sensor:'flow',max:0.8,when:mode,references_broken:2},
  {...base,category:'physical',kind:'rate',sensor:'temp',max_change:1.5},
  {category:'temporal',kind:'responds',sensor:'pump',other:'flow',sign:'positive',rise:0.5,change:3,within:5,checked:6,broken:2,first_record:101,steps:[{record:101,moved:0.2,delay:13}],references_broken:1},
  {category:'temporal',kind:'responds',sensor:'pump',other:'flow',sign:'negative',rise:0.5,change:3,within:5,checked:6,broken:1,first_record:9,steps:[{record:9,moved:0,delay:null}],references_broken:null}],
  insufficient:[{kind:'rate',sensor:'x',reason:'missing_sensor'},{kind:'responds',sensor:'pump',other:'flow',reason:'no_step'}],
  attribution:[{status:'between',category:'physical',a:'flow',b:null,sensors:[],flagged:[]}]});
 assert.deepEqual(own.map(i=>i.category),['physical','physical','temporal','temporal','insufficient','insufficient']);
 assert.equal(W.nwRelText(own[0]),'flow, 90 kayıttan 4 tanesinde flow ≤ 0,8 aralığının dışında: 12–40. kayıtlar, en çok 1,2. (kural: pump 0,5 altındayken (6 kayıt sonra)) '+t('nw.rel.refs.broken',{n:'2'}));
 assert.equal(W.nwRelText(own[1]),t('nw.rel.rate',{a:'temp',max:'1,5',n:'4',of:'90',from:'12',to:'40',ex:'1,2'}));
 assert.ok(W.nwRelText(own[2]).endsWith(t('nw.rel.late',{n:'13'})+' '+t('nw.rel.refs.steps',{n:'1'})));
 assert.ok(W.nwRelText(own[3]).endsWith(t('nw.rel.never')));
 assert.deepEqual(own.slice(4).map(i=>i.key),['nw.rel.short.alone.missing_sensor','nw.rel.short.no_step']);
 assert.equal(W.nwAttText(own[0].attribution),t('nw.att.alone.rule'));
 for(const key of ['nw.rel.cat.temporal','nw.rel.responds.negative','nw.rel.short.alone.no_record_in_condition'])assert.equal(STRINGS[key].length,2,key);
 console.log('window relation evidence verified.');
}
// What the marks say: relations per sensor, and only the start of a finding that lists fewer records than it counts.
{const {t}=require('./strings.js'),net={edges:[{a:'x',b:'y',state:'broken'},{a:'y',b:'z',state:'kept'}]};
 assert.deepEqual([W.nwLinks(net,'y'),W.nwLinks(net,'z'),W.nwLinks(net,'q')],[[2,1],[1,0],[0,0]]);
 assert.deepEqual(W.nwEventRows({kind:'empty_run',record:186,last:285,count:100})[1],[t('ct.nw.records'),'186–285']);
 assert.deepEqual(W.nwEventRows({kind:'empty_rate',record:186,last:205,count:100})[1],[t('ct.nw.starts'),t('ct.record',{n:'186'})]);
 assert.deepEqual(W.nwEventRows({kind:'change',record:9})[1],[t('ct.nw.starts'),t('ct.record',{n:'9'})]);
 assert.equal(W.nwEventRows(null)[0][1],t('ct.nw.sign.none'));}
