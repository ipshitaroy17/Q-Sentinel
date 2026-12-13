import test from 'node:test';
import assert from 'node:assert/strict';
import {DEFAULTS,STORAGE_KEY,comparison,exported,history,record,sharedConfiguration,shareURL}
  from '../web/static/js/experiment-history.js';

// Synthetic fixture for storage and formatting only. Live browser tests run Aer.
const result={intercepted:0,sifted:500,discarded:524,disclosed:125,undisclosed:375,mismatches:0,
  qber:0,full_error_simulator_only:0,sifting_efficiency:500/1024,seconds:.2,decision:'BELOW_THRESHOLD'};
const time='2026-12-12T10:00:00.000Z';
const entry=record(DEFAULTS,result,time);
function storage(){
  const store=new Map();
  return {getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)};
}
test('retain ten newest runs and reopen aggregate state',()=>{
  const disk=storage(), log=history(disk);
  for(let i=0;i<12;i++)log.add(record({...DEFAULTS,seed:i},result,time));
  assert.deepEqual(history(disk).list().map(x=>x.configuration.seed),[11,10,9,8,7,6,5,4,3,2]);
});
test('clearing removes the persisted record',()=>{
  const disk=storage(), log=history(disk);
  log.add(entry);log.clear();
  assert.equal(disk.getItem(STORAGE_KEY),undefined);
  assert.deepEqual(log.list(),[]);
});
test('unavailable storage keeps the current tab working',()=>{
  const fail=()=>{throw Error('Storage denied')};
  const log=history({getItem:fail,setItem:fail,removeItem:fail});
  log.add(entry);assert.equal(log.list().length,1);
  log.clear();assert.equal(log.list().length,0);
});
test('comparison selects two or three unique original entries',()=>{
  const next=record({...DEFAULTS,t:18},result,time);
  assert.deepEqual(comparison([entry,next],[1,0,1]),[next,entry]);
  assert.deepEqual(comparison([entry,next],[1]),[]);
  assert.deepEqual(comparison([entry,next],[0,2]),[]);
});
test('share URL round-trips valid settings and includes only explicit seeds',()=>{
  const address='http://127.0.0.1:8000/learn';
  for(const seed of [null,0,999]){
    const config={...DEFAULTS,eve:50,seed};
    const url=new URL(shareURL(address,{...config,candidate_keys:[1],message:'private'}));
    assert.equal(url.pathname,'/simulator');
    assert.deepEqual(sharedConfiguration(url.search),{config,invalid:false});
    assert.equal(url.searchParams.has('seed'),seed!==null);
    assert(!url.search.includes('private'));
  }
});
test('reject invalid, duplicate, and incomplete shared parameters',()=>{
  const valid='?n=128&eve=50&g=0&r=0&v=25&t=11';
  for(const query of ['?n=1024',valid+'&t=10',valid+'&seed=-1',
    valid.replace('eve=50','eve=51'),valid.replace('n=128','n=99999'),valid+'&seed=4294967296']){
    assert.deepEqual(sharedConfiguration(query),{config:null,invalid:true});
  }
});
test('storage and both exports remove extra/private data',()=>{
  const disk=storage(), log=history(disk);
  const dirty={...entry,configuration:{...DEFAULTS,candidate_keys:[1]},
    measured:{...result,plaintext:'private',revealed_alice:[1]}};
  log.add(dirty);
  const json=JSON.parse(exported(dirty,'json'));
  assert.deepEqual(json.measured,result);
  assert.equal(json.configuration.t,11);
  const csv=exported(dirty,'csv');
  assert.match(csv,/threshold_percent/);
  for(const data of [disk.getItem(STORAGE_KEY),csv,JSON.stringify(json)])assert(!/candidate_keys|plaintext|revealed_alice/.test(data));
});
test('corrupt persisted data starts an empty journal',()=>{
  const disk=storage();
  for(const invalid of ['{broken','{"items":[]}','[null,{"measured":{}}]']){
    disk.setItem(STORAGE_KEY,invalid);
    assert.deepEqual(history(disk).list(),[]);
  }
});
