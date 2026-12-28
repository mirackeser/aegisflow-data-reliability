// SPDX-License-Identifier: Apache-2.0
// The counting of tools/page_problems.cjs: no server needed.
'use strict';
const assert=require('assert'),M=require('./page_problems.cjs');
const c=(kind,sensors,before,after,cards=before,set='w')=>({set,case:1,kind,sensors,before,after,cards});
const cases=[c('healthy',[],['a'],[]),c('healthy',[],[],[]),c('process',[],['a','b'],['a']),
 c('offset',['a'],['a','b'],['a']),c('two',['a','b'],['a','b'],['a']),c('stuck',['b'],['a'],[]),c('fault',[],['x'],['x'],['x'],'real')];
const [cards,before,after,,realBefore]=M.summarise(cases);
assert.deepEqual([cards.when,before.when,after.when],['cards','before','after']);
assert.deepEqual([before.healthy,after.healthy,after.process],[{hits:1,n:2},{hits:0,n:2},{hits:1,n:1}]);
assert.deepEqual([before.flagged,before.found,before.exact],[{hits:3,n:3},{hits:2,n:3},{hits:1,n:3}]);   // the wrong sensor is no find
assert.deepEqual([after.flagged,after.found,after.exact],[{hits:2,n:3},{hits:2,n:3},{hits:1,n:3}]);      // one of two faulty sensors is not exact
assert.deepEqual([realBefore.set,realBefore.flagged,realBefore.found],['real',{hits:1,n:1},{hits:0,n:0}]);  // no known sensor: not scored
const q=(kind,unfit,quiet=true)=>({...c(kind,[],[],[]),quiet,unfit});
assert.equal(M.unfit([q('healthy',[]),q('healthy',['a','b']),q('healthy',['a','b'],false),q('stuck',['a','b'])]).split('\n').pop(),'| w | 1 of 2 | 0 of 0 | 1 of 1 |');
const text=M.markdown(cases);
assert.match(text,/\| w \| problems, with the rule \| 0\/2 \(0–66%\) \| 1\/1/);assert.match(text,/\| real \| any card \| – \| – \| 1\/1 \(21–100%\) \| – \| – \|/);
assert.deepEqual(M.named({findings:[{observation:{column:'b',check:'distribution_shift'},within:true}],inFile:[{column:'a',check:'flatline',also:[]},{check:'duplicate_rows',also:[]}]}),['','a']);
console.log('page problem counting verified.');
