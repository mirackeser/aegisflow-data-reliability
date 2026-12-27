// SPDX-License-Identifier: Apache-2.0
// The guided tour: only parts on the page become steps, and the card stays on the screen.
const assert=require('node:assert/strict');
const T=require('./tour.js');
assert.equal(T.TR_STEPS.length,11);
assert.deepEqual(T.trSteps(sel=>sel==='#sa-verdict'||sel==='.sa-files').map(s=>s.key),['files','verdict'],'missing parts are left out, order kept');
assert.deepEqual(T.trSteps(()=>false),[]);
const view={width:1200,height:800},card={width:380,height:200};
assert.deepEqual(T.trPlace({top:100,bottom:300,left:50},card,view),{top:312,left:50,side:'below'});
assert.deepEqual(T.trPlace({top:500,bottom:700,left:50},card,view),{top:288,left:50,side:'above'});
assert.equal(T.trPlace({top:100,bottom:760,left:50},card,view).side,'over');
assert.equal(T.trPlace({top:100,bottom:760,left:50},card,view).top,112);
assert.equal(T.trPlace({top:100,bottom:300,left:1100},card,view).left,808,'kept inside the right edge');
assert.equal(T.trPlace({top:100,bottom:300,left:-40},card,view).left,12,'kept inside the left edge');
assert.equal(T.trPlace({top:0,bottom:800,left:0},{width:380,height:900},view).top,12,'a card taller than the screen starts at the top margin');
assert.deepEqual(T.trPlace({top:-900,bottom:-200,left:16},card,view),{top:12,left:16,side:'edge'},'a part above the screen');
assert.deepEqual(T.trPlace({top:900,bottom:1400,left:16},card,view),{top:588,left:16,side:'edge'},'a part below the screen');
for(const top of [-5000,-300,0,200,700,799,1200])for(const height of [10,400,900]){
 const at=T.trPlace({top,bottom:top+height,left:16},card,view);
 assert.ok(at.top>=12&&at.top+card.height<=view.height-12,JSON.stringify([top,height,at]));}
console.log('guided tour verified.');
