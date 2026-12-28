'use strict';
// The agent office: the 36 agents at their desks in seven rooms, coloured by what each is doing in the latest agent
// run. States come only from the run (live "activity" while it runs, then the sealed record); nothing is invented.
// A task given from the bar below runs the whole sensor team on a file. The pure core is tested in Node
// (test_office.cjs).

// ---------- pure core ----------
const OF_ROOMS=[
 {key:'lead',agents:['A01','A02','A03','A04','A05','A06']},
 {key:'intake',agents:['A07','A10','A11','A15','A16']},
 {key:'rules',agents:['A08','A09','A14','A17','A18']},
 {key:'values',agents:['A12','A13','A19','A20','A21','A22']},
 {key:'explain',agents:['A23','A24','A25','A26','A27','A28']},
 {key:'fix',agents:['A29','A30','A31','A32']},
 {key:'govern',agents:['A33','A34','A35','A36']}];
const OF_AGENTS=OF_ROOMS.flatMap(r=>r.agents);
// Room rectangles on the floor (world units; x to the right-down, y to the left-down), two rows and a corridor.
const OF_PLAN={lead:[0,0,30,34],intake:[30,0,60,34],rules:[60,0,90,34],values:[90,0,120,34],
 explain:[0,44,40,80],fix:[40,44,80,80],govern:[80,44,120,80]};
const OF_STATES=['idle','working','done','not_needed','model_off','waiting','failed'];

// Each agent's state: 'working' while it runs, then 'done', 'not_needed' (the router did not pick it for this file),
// 'model_off' (it asks the local model, which is not running), 'waiting' (no input) or 'failed'; 'idle' before a run or when the agent has not started yet.
function ofStates(record,activity=[]){
 const out=Object.fromEntries(OF_AGENTS.map(id=>[id,'idle']));
 if(record){
  for(const a of record.agents||[]){
   if(!(a.agent_id in out))continue;
   const s=a.result?.status,code=a.result?.error_code;
   out[a.agent_id]=s==='COMPLETED'?'done':code==='NOT_SELECTED'?'not_needed':code==='MODEL_UNAVAILABLE'?'model_off':s==='FAILED'||s==='POLICY_DENIED'?'failed':'waiting';
  }
 }else for(const [id,s] of activity||[])if(id in out)out[id]=s==='finished'?'done':'working';
 return out;
}
// Why a quiet agent did not work, as the end of an 'of.why.' text key; null for every other state.
function ofWhy(id,states){
 const s=states[id];
 if(s==='model_off')return 'model_off';
 if(s!=='not_needed')return null;
 if(id==='A33')return states.A29==='model_off'?'no_advice':'nothing_to_approve';
 return id==='A31'||id==='A32'?'no_fix':'not_needed';
}
function ofCounts(states){
 const counts=Object.fromEntries(OF_STATES.map(s=>[s,0]));
 for(const s of Object.values(states))counts[s]++;
 return counts;
}
// Desk positions inside a room: up to three per row, evenly spaced, facing the corridor.
function ofDesks(room){
 const [x0,y0,x1,y1]=OF_PLAN[room.key],cols=3,rows=Math.ceil(room.agents.length/cols);
 return room.agents.map((id,i)=>{
  const col=i%cols,row=Math.floor(i/cols);
  return {id,x:x0+(x1-x0)*(col+0.5)/cols,y:y0+(y1-y0)*(row+0.62)/(rows+0.35)};
 });
}

if(typeof module!=='undefined')module.exports={OF_ROOMS,OF_AGENTS,OF_PLAN,ofStates,ofWhy,ofCounts,ofDesks};

// ---------- browser ----------
let ofRun=null,ofSelected=null,ofBusy=false,ofError='',ofTask='unit',ofTimer=null,ofLoaded=false;
const OF_K=5.2,OF_C=Math.cos(Math.PI/6)*OF_K,OF_S=Math.sin(Math.PI/6)*OF_K;
const ofP=(x,y,z=0)=>[(x-y)*OF_C,(x+y)*OF_S-z*OF_K*0.9];
const ofPts=points=>points.map(([x,y,z])=>ofP(x,y,z).map(v=>v.toFixed(1)).join(',')).join(' ');
const OF_COLOR={idle:'#A7AFB8',working:'#B89B68',done:'#398568',waiting:'#C9CFCB',not_needed:'#C9CFCB',model_off:'#B89B68',failed:'#C45D5D'};

function ofBox(x,y,w,d,hgt,top,left,right){
 return [svgEl('polygon',{points:ofPts([[x,y+d,0],[x+w,y+d,0],[x+w,y+d,hgt],[x,y+d,hgt]]),fill:left}),
  svgEl('polygon',{points:ofPts([[x+w,y,0],[x+w,y+d,0],[x+w,y+d,hgt],[x+w,y,hgt]]),fill:right}),
  svgEl('polygon',{points:ofPts([[x,y,hgt],[x+w,y,hgt],[x+w,y+d,hgt],[x,y+d,hgt]]),fill:top})];
}
function ofWall(a,b,hgt,cls){
 return svgEl('polygon',{class:cls,points:ofPts([[a[0],a[1],0],[b[0],b[1],0],[b[0],b[1],hgt],[a[0],a[1],hgt]])});
}
function ofDesk(desk,state){
 const {id,x,y}=desk,g=svgEl('g',{class:`of-desk ${state}${ofSelected===id?' selected':''}`,tabindex:'0',role:'button',
  'data-agent':id,'aria-label':`${afName(id)}: ${t('of.state.'+state)}`});
 g.append(svgEl('title',{},document.createTextNode(`${afName(id)} · ${t('of.state.'+state)}`)));
 g.append(svgEl('ellipse',{class:'of-glow',cx:ofP(x,y)[0],cy:ofP(x,y)[1],rx:OF_K*4.2,ry:OF_K*2.2}));
 // the person behind the desk: a body and a head, coloured by state
 const [bx,by]=ofP(x-1.8,y-1.8,4.6);
 g.append(...ofBox(x-3.2,y-3.2,2.8,2.8,1.6,'#5E6762','#4A524E','#3D4441'));  // the chair
 g.append(svgEl('path',{class:'of-body',d:`M${bx-OF_K*1.7} ${by+OF_K*1.6}Q${bx-OF_K*1.7} ${by-OF_K*1.5} ${bx} ${by-OF_K*1.5}Q${bx+OF_K*1.7} ${by-OF_K*1.5} ${bx+OF_K*1.7} ${by+OF_K*1.6}Z`,fill:OF_COLOR[state]}));
 g.append(svgEl('circle',{class:'of-head',cx:bx,cy:by-OF_K*2.7,r:OF_K*1.25}));
 // the desk with a screen
 g.append(...ofBox(x-2.8,y-0.4,5.6,2.8,2.4,'#f1e2c8','#cdb491','#b89c78'));
 const screen=ofP(x-0.2,y-0.2,5.4);
 g.append(svgEl('rect',{class:'of-screen',x:screen[0]-OF_K*1.5,y:screen[1]-OF_K*0.2,width:OF_K*2.6,height:OF_K*1.6,rx:1.5}));
 // the name tag above the head
 const [tx,ty]=ofP(x-1.8,y-1.8,11.2),label=afName(id),w=Math.max(40,label.length*5.5+18);
 const tag=svgEl('g',{class:'of-tag'});
 tag.append(svgEl('rect',{x:tx-w/2,y:ty-9.5,width:w,height:16,rx:8}),svgEl('circle',{cx:tx-w/2+8,cy:ty-1.5,r:3.2,fill:OF_COLOR[state]}),
  svgEl('text',{x:tx-w/2+15,y:ty+2},document.createTextNode(label)));
 g.append(tag);
 g.addEventListener('click',()=>ofSelect(id));
 g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();ofSelect(id);}});
 return g;
}
function ofScene(states){
 const corners=[[-4,-4],[124,-4],[124,84],[-4,84]].map(([x,y])=>ofP(x,y));
 const xs=corners.map(c=>c[0]),ys=corners.map(c=>c[1]);
 const pad=24,top=Math.min(...ys)-60,left=Math.min(...xs)-pad,width=Math.max(...xs)-left+pad,height=Math.max(...ys)-top+pad+10;
 const svg=svgEl('svg',{class:'of-scene',viewBox:`${left.toFixed(0)} ${top.toFixed(0)} ${width.toFixed(0)} ${height.toFixed(0)}`,
  role:'group','aria-label':t('of.scene')});
 // floor slab
 svg.append(svgEl('polygon',{class:'of-slab',points:ofPts([[-4,84,0],[124,84,0],[124,84,-3],[-4,84,-3]])}),
  svgEl('polygon',{class:'of-slab side',points:ofPts([[124,-4,0],[124,84,0],[124,84,-3],[124,-4,-3]])}),
  svgEl('polygon',{class:'of-floor',points:ofPts([[-4,-4,0],[124,-4,0],[124,84,0],[-4,84,0]])}));
 // outer back walls with windows
 svg.append(ofWall([-4,-4],[124,-4],13,'of-outer'),ofWall([-4,-4],[-4,84],13,'of-outer left'));
 for(let x=6;x<124;x+=16)svg.append(svgEl('polygon',{class:'of-window',points:ofPts([[x,-4,4],[x+9,-4,4],[x+9,-4,11],[x,-4,11]])}));
 for(let y=8;y<84;y+=18)svg.append(svgEl('polygon',{class:'of-window',points:ofPts([[-4,y,4],[-4,y+10,4],[-4,y+10,11],[-4,y,11]])}));
 const rooms=OF_ROOMS.map(room=>({room,rect:OF_PLAN[room.key]}));
 for(const {room,rect:[x0,y0,x1,y1]} of rooms){
  const active=room.agents.some(id=>states[id]==='working');
  svg.append(svgEl('polygon',{class:'of-room'+(active?' active':''),points:ofPts([[x0+0.6,y0+0.6,0],[x1-0.6,y0+0.6,0],[x1-0.6,y1-0.6,0],[x0+0.6,y1-0.6,0]])}));
  svg.append(ofWall([x0+0.6,y0+0.6],[x1-0.6,y0+0.6],5,'of-glass back'),ofWall([x0+0.6,y0+0.6],[x0+0.6,y1-0.6],5,'of-glass back'));
 }
 // desks, far to near
 const desks=rooms.flatMap(({room})=>ofDesks(room)).sort((a,b)=>(a.x+a.y)-(b.x+b.y));
 for(const desk of desks)svg.append(ofDesk(desk,states[desk.id]));
 // front glass walls with a door gap, then the room names
 for(const {room,rect:[x0,y0,x1,y1]} of rooms){
  const mid=(x0+x1)/2;
  svg.append(ofWall([x0+0.6,y1-0.6],[mid-3,y1-0.6],5,'of-glass'),ofWall([mid+3,y1-0.6],[x1-0.6,y1-0.6],5,'of-glass'),
   ofWall([x1-0.6,y0+0.6],[x1-0.6,y1-0.6],5,'of-glass'));
  const [lx,ly]=ofP(x0+1.5,y1+2.2,0),label=t('of.room.'+room.key).toLocaleUpperCase(locale()),w=label.length*5.6+18;
  const g=svgEl('g',{class:'of-room-label'});
  g.append(svgEl('rect',{x:lx-4,y:ly-10,width:w,height:15,rx:4}),svgEl('text',{x:lx+5,y:ly+1},document.createTextNode(label)));
  svg.append(g);
 }
 // plants along the corridor
 for(const x of [18,58,98])svg.append(...ofBox(x,38,2.4,2.4,1.8,'#9a7b58','#7b5f42','#6a5139'),
  svgEl('circle',{class:'of-plant',cx:ofP(x+1.2,39.2,4.4)[0],cy:ofP(x+1.2,39.2,4.4)[1],r:OF_K*1.7}));
 return svg;
}

// The team list beside the office, room by room.
function ofTeam(states){
 return h('aside',{class:'of-team','aria-label':t('of.team')},
  h('div',{class:'of-team-head'},h('h2',{text:t('of.team')}),h('span',{class:'of-team-n',text:t('of.team.n',{n:N(OF_AGENTS.length)})})),
  OF_ROOMS.map(room=>h('section',{class:'of-group'},
   h('h3',{text:t('of.room.'+room.key)}),
   h('ul',{},room.agents.map(id=>h('li',{},
    h('button',{type:'button',class:`of-member ${states[id]}${ofSelected===id?' selected':''}`,'aria-pressed':String(ofSelected===id),onclick:()=>ofSelect(id)},
     h('span',{class:'of-avatar',text:id.slice(1)}),
     h('span',{class:'of-member-name',text:afName(id)}),
     h('span',{class:'of-pill '+states[id],text:t('of.state.'+states[id])}))))))));
}
// What the clicked agent did, in plain sentences (the same text as the analysis page's agent panel).
function ofDetail(states){
 if(!ofSelected)return h('p',{class:'of-tip',text:t('of.tip')});
 const id=ofSelected,record=ofRun?.record||null,a=record?afAgent(record,id):null;
 const quiet=ofWhy(id,states);
 const body=quiet?h('p',{text:t('of.why.'+quiet)}):a&&a.state==='done'?(a.claims.length?h('ul',{class:'of-claims'},a.claims.map(c=>h('li',{text:t(c.key,afParams(c.params))}))):h('p',{text:t('af.output.none')}))
  :a?h('p',{text:t('af.state.'+a.state)+(a.code?' · '+tt('flow.code.'+a.code,a.code):'')})
  :h('p',{text:t('of.state.'+states[id])});
 return h('div',{class:'of-detail',role:'region','aria-labelledby':'of-detail-title'},
  h('div',{class:'of-detail-head'},h('h3',{id:'of-detail-title',text:afName(id)}),h('span',{class:'of-pill '+states[id],text:t('of.state.'+states[id])}),
   h('button',{type:'button',class:'secondary',onclick:()=>ofSelect(null)},t('af.close'))),
  h('p',{class:'of-does',text:tt('af.does.'+id,t('role.'+id+'.does'))}),body);
}
// The task bar: pick a file for the whole team and give it the job.
function ofBar(){
 const last=typeof saResult!=='undefined'&&saResult?.body?.csv_b64?saResult:null;
 const options=[...SA_EXAMPLES.map(e=>h('option',{value:e.key,selected:ofTask===e.key,text:t('sa.ex.'+e.key)})),
  last?h('option',{value:'last',selected:ofTask==='last',text:t('of.task.last',{name:last.fileName})}):null];
 return h('form',{class:'of-bar',onsubmit:e=>{e.preventDefault();ofGive();}},
  h('label',{for:'of-task',text:t('of.task')}),
  h('select',{id:'of-task',onchange:e=>{ofTask=e.target.value;}},options),
  h('button',{type:'submit',class:'primary',disabled:ofBusy||ofRunning()},t(ofBusy||ofRunning()?'of.give.busy':'of.give')),
  ofError?h('p',{class:'of-error',role:'alert',text:ofError}):null);
}
const ofRunning=()=>!!(ofRun&&!ofRun.record&&!ofRun.gone);
function ofView(){
 const states=ofStates(ofRun?.record||null,ofRun?.activity||[]),counts=ofCounts(states);
 const status=!ofRun?'none':ofRunning()?'running':'done';
 return h('div',{id:'of-view',class:'of-view'},
  h('div',{class:'of-stats',role:'status'},
   h('span',{class:'of-status '+status,text:t('of.status.'+status,{name:ofRun?.name||''})}),
   OF_STATES.filter(s=>s!=='idle'&&(counts[s]||['working','done','failed'].includes(s))).map(s=>h('span',{class:'of-count '+s},h('i',{}),h('b',{text:N(counts[s])}),t('of.state.'+s)))),
  h('div',{class:'of-layout'},
   h('div',{class:'of-stage'},ofScene(states),ofDetail(states),ofBar()),
   ofTeam(states)));
}
function ofRepaint(){
 const old=document.getElementById('of-view');
 if(!old)return;
 const focused=document.activeElement?.dataset?.agent||null,fresh=ofView();
 old.replaceWith(fresh);
 if(focused)fresh.querySelector(`.of-desk[data-agent="${focused}"]`)?.focus();
}
function ofSelect(id){ofSelected=ofSelected===id?null:id;ofRepaint();}
function renderOffice(){
 $('screen-office').replaceChildren(ofView());
 if(!connected)return;
 if(!ofLoaded){ofLoaded=true;ofLoadLatest();}
 else if(typeof afRun!=='undefined'&&afRun?.runId&&afRun.runId!==ofRun?.runId)ofFollow(afRun.runId).catch(()=>{});
}
// The latest run: the analysis page's own (afRun) when there is one, else the newest stored run.
async function ofLoadLatest(){
 try{
  let runId=typeof afRun!=='undefined'&&afRun?.runId?afRun.runId:null;
  if(!runId){const listing=await request('/api/agents/runs');runId=listing.runs?.[0]?.run_id||null;}
  if(runId)await ofFollow(runId);
 }catch{ofLoaded=false;}
}
async function ofFollow(runId){
 clearTimeout(ofTimer);
 const detail=await request('/api/agents/runs/'+encodeURIComponent(runId));
 ofRun={runId,name:detail.input?.name||'',activity:detail.activity||[],record:detail.record||null,gone:detail.state==='error'};
 ofRepaint();
 if(ofRunning())ofTimer=setTimeout(()=>ofFollow(runId).catch(()=>{}),700);
}
async function ofGive(){
 if(ofBusy||ofRunning()||!requireSession())return;
 ofBusy=true;ofError='';ofSelected=null;ofRepaint();
 try{
  let refs,csv,name;
  let asOf=SA_AS_OF;
  if(ofTask==='last'&&saResult?.body?.csv_b64){refs=saResult.refsB64;csv=saResult.body.csv_b64;name=saResult.fileName;asOf=saResult.body.as_of??null;}
  else{
   const example=SA_EXAMPLES.find(e=>e.key===ofTask)||SA_EXAMPLES[0];
   const load=async file=>{const r=await fetch('/examples/'+file,{cache:'no-store'});if(!r.ok)throw new Error();return blBase64(new File([await r.blob()],file));};
   [refs,csv]=await Promise.all([Promise.all([load('reference.csv')]),load(example.file)]);name=example.file;
  }
  await request('/api/baselines/save','POST',JSON.stringify({name:SA_BASELINE,references_b64:refs,analysis:true}),JSON_HEADERS);
  const {run_id}=await request('/api/agents/run','POST',JSON.stringify({csv_b64:csv,baseline:SA_BASELINE,as_of:asOf,name,team:'sensor',references_b64:refs}),JSON_HEADERS);
  ofRun={runId:run_id,name,activity:[],record:null};
  ofBusy=false;await ofFollow(run_id);
 }catch(failure){ofBusy=false;ofError=failure.status===409?t('of.err.busy'):t('of.err');ofRepaint();}
}
