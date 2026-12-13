// Only allowlisted configuration and aggregate values cross storage/export boundaries.
export const STORAGE_KEY = 'qsentinel.experiments.v1';
export const DEFAULTS = {n:1024,eve:0,g:0,r:0,v:25,t:11,seed:null};
const ranges = {eve:[0,100,5],g:[0,15,1],r:[0,15,1],v:[10,75,5],t:[1,30,1]};
const decisions = ['BELOW_THRESHOLD','ABORT','INCONCLUSIVE'];
const counts = ['intercepted','sifted','discarded','disclosed','undisclosed','mismatches'];
const rates = ['qber','full_error_simulator_only','sifting_efficiency'];
const limitation = 'Educational Aer simulation. A below-threshold sample does not establish security; an abort does not identify its cause.';

export function configuration(c) {
  if (!c || ![16,128,256,512,1024,2048].includes(c.n)) return null;
  const result = {n:c.n};
  for (const [field,[min,max,step]] of Object.entries(ranges)) {
    const x=c[field];
    if (!Number.isInteger(x)||x<min||x>max||(x-min)%step) return null;
    result[field]=x;
  }
  if(c.seed!==null&&(!Number.isInteger(c.seed)||c.seed<0||c.seed>4294967295))return null;
  return {...result,seed:c.seed};
}

export function sharedConfiguration(search) {
  const params=new URLSearchParams(search);
  const fields=Object.keys(DEFAULTS);
  if(!fields.some(field=>params.has(field)))return {config:null,invalid:false};
  const result={seed:null};
  for(const field of fields) {
    if(field==='seed'&&!params.has(field))continue;
    const list=params.getAll(field);
    if(list.length!==1||!/^\d{1,10}$/.test(list[0]))return {config:null,invalid:true};
    result[field]=Number(list[0]);
  }
  const config=configuration(result);
  return {config,invalid:!config};
}

export function shareURL(current, config) {
  const checked=configuration(config);
  if(!checked)throw Error('Check the values before sharing.');
  const url=new URL('/simulator',current);
  for(const [name,value] of Object.entries(checked))if(value!==null)url.searchParams.set(name,value);
  return url.href;
}

export function record(config, result, timestamp=new Date().toISOString()) {
  const checked=configuration(config);
  if(!checked||!result||!decisions.includes(result.decision)||!Number.isFinite(Date.parse(timestamp)))return null;
  const measured={};
  for(const field of counts){
    if(!Number.isInteger(result[field])||result[field]<0||result[field]>checked.n)return null;
    measured[field]=result[field];
  }
  for(const field of rates){
    const value=result[field];
    if(value!==null&&(!Number.isFinite(value)||value<0||value>1))return null;
    measured[field]=value;
  }
  if(!Number.isFinite(result.seconds)||result.seconds<0)return null;
  return {timestamp:new Date(timestamp).toISOString(),configuration:checked,
    measured:{...measured,seconds:result.seconds,decision:result.decision}};
}

export function history(storage) {
  let entries=[];
  try {
    const saved=JSON.parse(storage?.getItem(STORAGE_KEY)||'[]');
    if(Array.isArray(saved))entries=saved.slice(0,10).map(item=>item&&record(item.configuration,item.measured,item.timestamp)).filter(Boolean);
  } catch { /* This tab still works when storage is unavailable. */ }
  function write(){try{storage?.setItem(STORAGE_KEY,JSON.stringify(entries));}catch{ /* In-memory fallback. */ }}
  return {
    list:()=>entries.slice(),
    add(entry){
      const safe=entry&&record(entry.configuration,entry.measured,entry.timestamp);
      if(safe){entries=[safe,...entries].slice(0,10);write();}
    },
    clear(){entries=[];try{storage?.removeItem(STORAGE_KEY);}catch{ /* In-memory fallback. */ }},
  };
}

export function comparison(entries, indices) {
  const unique=[...new Set(indices)];
  return unique.length>=2&&unique.length<=3&&unique.every(i=>Number.isInteger(i)&&entries[i])
    ?unique.map(i=>entries[i]):[];
}

export function exported(entry, format) {
  const safe=record(entry.configuration,entry.measured,entry.timestamp);
  if(!safe)throw Error('No valid result to export.');
  const payload={...safe,rate_units:'measured rates are fractions; configuration rates are percentages',educational_limitations:limitation};
  if(format==='json')return JSON.stringify(payload,null,2)+'\n';
  const flat={timestamp:payload.timestamp,transmission_size:safe.configuration.n,
    interception_percent:safe.configuration.eve,gate_percent:safe.configuration.g,readout_percent:safe.configuration.r,
    verification_percent:safe.configuration.v,threshold_percent:safe.configuration.t,seed:safe.configuration.seed,
    ...safe.measured,rate_units:payload.rate_units,educational_limitations:limitation};
  const field=value=>'"'+String(value??'').replaceAll('"','""')+'"';
  return Object.keys(flat).join(',')+'\r\n'+Object.values(flat).map(field).join(',')+'\r\n';
}
