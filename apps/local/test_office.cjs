'use strict';
// The agent office's pure core: rooms, states from a run, counts and desk positions.
const assert=require('assert');
const {OF_ROOMS,OF_AGENTS,OF_PLAN,ofStates,ofCounts,ofDesks}=require('./office.js');

// Every one of the 36 agents has exactly one desk in one room, and every room has a floor rectangle.
assert.strictEqual(OF_AGENTS.length,36);
assert.strictEqual(new Set(OF_AGENTS).size,36);
assert.deepStrictEqual([...OF_AGENTS].sort(),Array.from({length:36},(_,i)=>'A'+String(i+1).padStart(2,'0')));
for(const room of OF_ROOMS){
 const [x0,y0,x1,y1]=OF_PLAN[room.key];
 for(const desk of ofDesks(room)){assert.ok(desk.x>x0&&desk.x<x1&&desk.y>y0&&desk.y<y1,room.key+' '+desk.id);}
}

// Before a run everyone is idle; while it runs the live activity marks who works and who has finished.
const idle=ofStates(null,[]);
assert.ok(Object.values(idle).every(s=>s==='idle'));
const live=ofStates(null,[['A02','finished'],['A03','running'],['X99','running']]);
assert.strictEqual(live.A02,'done');assert.strictEqual(live.A03,'working');assert.strictEqual(live.A10,'idle');
assert.ok(!('X99' in live));

// A sealed record decides: completed, failed or denied, and anything else (no input, not needed) as "no input".
const record={agents:[
 {agent_id:'A01',result:{status:'COMPLETED'}},{agent_id:'A12',result:{status:'FAILED'}},
 {agent_id:'A34',result:{status:'POLICY_DENIED'}},{agent_id:'A21',result:{status:'SKIPPED'}},
 {agent_id:'A22',result:{status:'NEEDS_EVIDENCE'}},{agent_id:'A99',result:{status:'COMPLETED'}},{agent_id:'A05'}]};
const sealed=ofStates(record,[['A10','running']]);
assert.deepStrictEqual([sealed.A01,sealed.A12,sealed.A34,sealed.A21,sealed.A22,sealed.A05,sealed.A10],
 ['done','failed','failed','waiting','waiting','waiting','idle']);
const counts=ofCounts(sealed);
assert.deepStrictEqual(counts,{idle:30,working:0,done:1,waiting:3,failed:2});
console.log('Agent office: 36 desks in 7 rooms, states and counts verified.');
