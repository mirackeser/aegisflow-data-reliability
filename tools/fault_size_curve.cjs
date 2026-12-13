// Fault-size curve on real sensor data: how large a planted fault must be before the analysis finds it.
// Same data, windows, analysis and counting rule as tools/real_data_fault_trial.cjs; each fault kind is planted at
// several sizes on the same column and at the same places, so only the size differs between the points of a curve.
// Spikes and offsets are in the column's standard deviations in the new window; unit errors are a factor.
//
//   node tools/fault_size_curve.cjs <AirQualityUCI.csv> [normal|sensitive|loose] > curve.json
//
// Needs `python3 apps/local/workbench.py` on 127.0.0.1:8765. Nothing is written to the history.
'use strict';
const path=require('path');
const T=require(path.join(__dirname,'real_data_fault_trial.cjs'));

const SIZES={spike:[3,5,7,10],offset:[0.5,1,2,3],unit:[1.5,2,5,10]};
const SEED=20261213;

// Wilson 95 % interval for successes out of trials, rounded to 4 places like check_evaluation.wilson.
function wilson(successes,trials,z=1.96){
 if(!trials)return null;
 const p=successes/trials,d=1+z*z/trials,c=(p+z*z/(2*trials))/d,h=z*Math.sqrt(p*(1-p)/trials+z*z/(4*trials*trials))/d;
 const r=x=>Math.round(x*1e4)/1e4;
 return [r(Math.max(0,c-h)),r(Math.min(1,c+h))];
}

// The planted rows for one kind and size. The seed fixes the places, so every size of a curve uses the same ones.
function plantAt(kind,rows,col,size,seed){
 T.reseed(seed);
 return T.FAULTS[kind](rows,col,T.stats(rows,col),size);
}

// One seed per window and kind: the column and the places stay fixed across sizes.
const seedOf=(w,kindIndex)=>SEED+w*100+kindIndex;

// Per kind and size: planted, found, under "Problems", each rate with its Wilson interval.
function summarise(outcomes){
 const out={};
 for(const {kind,size,hit,inProblems} of outcomes){
  const row=((out[kind]??={})[size]??={planted:0,found:0,in_problems:0});
  row.planted++;row.found+=hit?1:0;row.in_problems+=inProblems?1:0;
 }
 for(const sizes of Object.values(out))for(const row of Object.values(sizes)){
  row.found_wilson95=wilson(row.found,row.planted);row.in_problems_wilson95=wilson(row.in_problems,row.planted);
 }
 return out;
}

async function main(src,sens){
 const {reference,run}=await T.client(sens);
 const windows=T.windowsOf(T.load(src)),outcomes=[];
 for(let w=1;w<windows.length;w++){
  const rows=windows[w],usable=T.usableColumns(rows,windows[w-1]);
  if(!usable.length)continue;
  const refRates=await reference(windows[w-1]),before=T.keys(await run(rows,refRates));
  for(const [i,kind] of Object.keys(SIZES).entries()){
   T.reseed(seedOf(w,i));
   const col=T.pick(usable),name=T.NAMES[col-1];
   for(const size of SIZES[kind]){
    const m=await run(plantAt(kind,rows,col,size,seedOf(w,i)+50).rows,refRates);
    outcomes.push({kind,size,...T.verdict(kind,before,m,name)});
   }
  }
 }
 return {sensitivity:sens,windows:windows.length,sizes:SIZES,curve:summarise(outcomes)};
}

module.exports={SIZES,wilson,plantAt,seedOf,summarise};
if(require.main===module){
 const [src,sens='normal']=process.argv.slice(2);
 if(!src){console.error('usage: node tools/fault_size_curve.cjs <AirQualityUCI.csv> [normal|sensitive|loose]');process.exit(2);}
 main(src,sens).then(r=>console.log(JSON.stringify(r,null,1))).catch(e=>{console.error(e.message);process.exit(1);});
}
