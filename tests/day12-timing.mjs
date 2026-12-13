// Local-only QA: 12 serial measurements and three simultaneous Aer requests.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
const base=process.env.QS_URL||'http://127.0.0.1:8000';
const headers={'X-QSentinel-Action':'1','Content-Type':'application/json'};
async function request(path,config){
  const start=performance.now();
  const response=await fetch(base+path,config?{method:'POST',headers,body:JSON.stringify(config)}:{});
  const bytes=await response.arrayBuffer();
  return {status:response.status,end_to_end_ms:performance.now()-start,
    response_bytes:bytes.byteLength,result:JSON.parse(new TextDecoder().decode(bytes))};
}
const runs=[];
for(const signals of [128,512,1024,2048]){
  for(const [mode,interception,gate_noise,readout_noise] of [['ideal',0,0,0],['intercepted',.5,0,0],['noisy',0,.02,.02]]){
    const config={signals,interception,gate_noise,readout_noise,seed:1212};
    const measurement=await request('/api/simulate',config);
    runs.push({mode,signals,...measurement});
    assert.equal(measurement.status,200);
    const r=measurement.result;
    assert.equal(r.sifted+r.discarded,signals);
    assert.equal(r.disclosed+r.undisclosed,r.sifted);
    assert(r.mismatches<=r.disclosed);
  }
}
const busy={signals:2048,interception:1,gate_noise:.05,readout_noise:.05,seed:1213};
const start=Array.from({length:3},()=>request('/api/simulate',busy));
const [health,...parallel]=await Promise.all([request('/api/health'),...start]);
assert.equal(health.status,200);
assert.deepEqual(parallel.map(x=>x.status).sort(),[200,503,503]);
assert(parallel.filter(x=>x.status===503).every(x=>x.result.error.code==='AER_BUSY'));
await mkdir('outputs/day12',{recursive:true});
await writeFile('outputs/day12/api-timing.json',JSON.stringify({runs,health,parallel},null,2)+'\n');
console.log('12 completed timing requests; simultaneous Aer requests returned one 200 and two AER_BUSY responses.');
