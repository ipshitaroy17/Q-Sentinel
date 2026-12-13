// Run with Node 22+ and Chrome installed, against the local Uvicorn server.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtemp, mkdir, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {setTimeout as delay} from 'node:timers/promises';

const base = process.env.QS_URL || 'http://127.0.0.1:8000';
const out = resolve(process.env.QS_OUTPUT || 'outputs/day10');
const shots = join(out,'screenshots'), downloads = await mkdtemp(join(tmpdir(),'qsentinel-download-'));
await mkdir(shots,{recursive:true});
const profile = await mkdtemp(join(tmpdir(),'qsentinel-chrome-'));
const chrome = process.env.QS_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const processChrome = spawn(chrome, ['--headless=new','--disable-background-networking','--no-first-run',
  '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'], {stdio:'ignore',windowsHide:true});
let launchError;
processChrome.on('error',error=>{launchError=error;});
async function until(check, label, duration=18000){
  const deadline=Date.now()+duration;
  while(Date.now()<deadline){
    const result=await check();
    if(result)return result;
    await delay(120);
  }
  throw Error('Timed out: '+label);
}

const evidence={layouts:[],referenceComparison:[],experiments:{},errors:[],network:[]};
let connection;
try {
  const port=await until(async()=>{
    if(launchError)throw launchError;
    try{return (await readFile(join(profile,'DevToolsActivePort'),'utf8')).trim().split(/\r?\n/)[0];}catch{return null;}
  },'Chrome launch');
  const target=await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`,{method:'PUT'})).json();
  connection=new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((done,fail)=>{connection.onopen=done;connection.onerror=fail;});
  let counter=0;
  const waiters=new Map();
  const requests=new Map();
  const replies=[];
  let appPhase=false;
  connection.onmessage=event=>{
    const {id,method,error,result,params}=JSON.parse(event.data);
    if(id){
      const waiter=waiters.get(id);
      waiters.delete(id);
      if(error)waiter?.reject(Error(error.message));else waiter?.resolve(result);
    }
    if(!appPhase)return;
    if(method==='Runtime.exceptionThrown')evidence.errors.push(params.exceptionDetails.exception?.description||params.exceptionDetails.text);
    if(method==='Runtime.consoleAPICalled'&&params.type==='error')evidence.errors.push(params.args.map(item=>item.value||item.description).join(' '));
    if(method==='Network.requestWillBeSent')requests.set(params.requestId,params.request.url);
    if(method==='Network.responseReceived'&&params.response.url.startsWith(base)){
      if(params.response.status>=400)evidence.network.push([params.response.status,params.response.url]);
      if(params.response.url.includes('/api/'))replies.push({url:params.response.url,id:params.requestId,status:params.response.status});
    }
    if(method==='Network.loadingFailed'&&!params.canceled)evidence.network.push([params.errorText,requests.get(params.requestId)]);
  };
  function call(method,params={}){
    return new Promise((resolve,reject)=>{
      const id=++counter;waiters.set(id,{resolve,reject});
      connection.send(JSON.stringify({id,method,params}));
    });
  }
  async function js(expression){
    const result=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
    if(result.exceptionDetails)throw Error(result.exceptionDetails.exception?.description||result.exceptionDetails.text);
    return result.result.value;
  }
  const click=selector=>js(`document.querySelector(${JSON.stringify(selector)}).click()`);
  const select=(selector,value)=>js(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.value=${JSON.stringify(String(value))};e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));})()`);
  const dom=(selector)=>js(`document.querySelector(${JSON.stringify(selector)})?.innerText`);
  async function navigate(url){
    await call('Page.navigate',{url});
    await until(()=>js(`location.href===${JSON.stringify(url)}&&document.readyState==='complete'`),url);
    await js('document.fonts.ready.then(()=>true)');
    await delay(100);
  }
  async function size(width,height,mobile=false){
    await call('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile});
    await call('Emulation.setTouchEmulationEnabled',{enabled:mobile});
  }
  async function layout(route,width){
    const result=await js("({width:innerWidth, actual:document.documentElement.scrollWidth, title:document.querySelector('h1')?.innerText})");
    assert(result.title,`${route} missing heading`);
    if(result.actual>width+1){
      const detail=await js("[...document.querySelectorAll('main *')].filter(e=>e.getBoundingClientRect().right>innerWidth).filter(e=>!e.closest('.mq')).slice(0,12).map(e=>e.tagName+'.'+e.className)");
      assert.fail(`${route} overflows at ${width}: ${result.actual} (${detail})`);
    }
    evidence.layouts.push({route,...result});
  }
  async function screenshot(name,selector){
    if(selector)await js(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({block:'start',behavior:'instant'})`);
    await delay(240);
    const {data}=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
    await writeFile(join(shots,name+'.png'),Buffer.from(data,'base64'));
  }
  async function latest(path){
    const reply=replies.filter(item=>item.url.endsWith(path)).at(-1);
    assert(reply && reply.status===200,path);
    const body=await call('Network.getResponseBody',{requestId:reply.id});
    return JSON.parse(body.body);
  }
  for(const name of ['Page','Runtime','Network'])await call(name+'.enable');
  await call('Page.setDownloadBehavior',{behavior:'allow',downloadPath:downloads});
  await size(1440,1024);
  const pages=[['/','01-home','01-home-option-a'],['/simulator','02-simulator','02-simulator'],
    ['/circuit-lab','03-circuit-lab','03-circuit-lab'],['/encryption-lab','04-encryption-lab','04-encryption-lab'],
    ['/research','05-research','05-research'],['/learn','06-learn-bb84',null]];
  const geometry="(()=>{const h=document.querySelector('h1'),css=getComputedStyle(h);return {text:h.textContent.trim().replace(/\\s+/g,' '),font:css.fontFamily,size:css.fontSize,paper:getComputedStyle(document.body).backgroundColor, ink:css.color}})()";
  for(const [route,name,reference] of pages){
    let original=null;
    if(reference) {
      appPhase=false;
      await navigate(pathToFileURL(resolve('design-references',reference+'.html')).href);
      original=await js(geometry);
    }
    appPhase=true;
    await navigate(base+route);
    await layout(route,1440);
    await screenshot(name+'-desktop');
    if(original) {
      const working=await js(geometry);
      assert.deepEqual(working,original,route+' approved headline, sizing and palette');
      evidence.referenceComparison.push({route,...working});
    }
  }

  if (!process.env.QS_LAYOUT_ONLY) {
  await navigate(base+'/');
  await until(()=>js("document.querySelector('.cu').textContent==='305'"),'Home benchmark count');
  await click('#ev');
  assert.equal(await js("document.querySelector('#ev').getAttribute('aria-pressed')"),'true');
  await click('a.btn.go[href="/simulator"]');
  await until(()=>js("location.pathname==='/simulator'&&!!document.querySelector('#res .empty')"),'Enter the Lab');
  for(const [preset,tag] of [['ideal','ideal'],['eve','interception'],['noise','noise']]){
    await click(`#ps [data-p="${preset}"]`);
    await select('#n',256);
    await select('#s',123);
    const prior=replies.filter(x=>x.url.endsWith('/api/simulate')).length;
    if(process.env.QS_DAY12)await js("(()=>{const b=document.querySelector('#run');b.click();b.click();})()");
    else await click('#run');
    await until(()=>js("document.querySelector('#res .pan .qb')?.textContent"),tag+' simulation');
    const result=await latest('/api/simulate');
    if(process.env.QS_DAY12)assert.equal(replies.filter(x=>x.url.endsWith('/api/simulate')).length,prior+1);
    evidence.experiments[tag]=result;
    assert.equal(result.configuration.signals,256);
    if(tag==='ideal')assert.equal(result.qber,0);
  }
  await screenshot('10-simulator-completed','#res');
  await select('#t',15);
  assert(await js("document.querySelector('#res').classList.contains('stale')"));
  if(process.env.QS_DAY11){
    assert.equal(await js("document.querySelectorAll('#journal-list li').length"),3);
    await click('[data-compare="0"]');await click('[data-compare="1"]');
    assert.match(await dom('#comparison-table'),/Full sifted error/);
    await screenshot('13-experiment-comparison','#comparison-table');
    await click('#journal-list li:nth-child(2) button:nth-of-type(1)');
    assert.match(await dom('#res'),/10.00%/);
    await click('#journal-list li:nth-child(2) button:nth-of-type(2)');
    assert.equal(await js("document.querySelector('#eve').value"),'50');
    assert.equal(await js("document.querySelector('#res').classList.contains('stale')"),false);
    for(const format of ['json','csv']) {
      await click('#export-'+format);
      const exported=await until(async()=>{try{return await readFile(join(downloads,'q-sentinel-experiment.'+format),'utf8')}catch{return null}},'export '+format);
      assert(!/candidate_keys|measured_bits|plaintext|revealed_alice/.test(exported));
      if(format==='json')assert.equal(JSON.parse(exported).measured.qber,.1);
      else assert(exported.includes('threshold_percent'));
    }
    await js("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:()=>Promise.reject(Error('test fallback'))}})");
    await click('#share-config');
    const url=await until(()=>js("document.querySelector('#share-fallback').value"),'share URL');
    const runsBefore=replies.filter(x=>x.url.endsWith('/api/simulate')).length;
    await navigate(url);
    await until(()=>js("document.querySelector('#setup-notice').textContent.includes('Shared')"),'shared settings');
    assert.equal(await js("document.querySelector('#eve').value"),'50');
    assert.equal(await js("document.querySelector('#s').value"),'123');
    assert.equal(replies.filter(x=>x.url.endsWith('/api/simulate')).length,runsBefore);
    assert(!/candidate_keys|measured_bits|plaintext|revealed_alice/.test(await js("localStorage.getItem('qsentinel.experiments.v1')")));
    await click('#clear-history');
    assert.equal(await js("localStorage.getItem('qsentinel.experiments.v1')"),null);
    await navigate(base+'/simulator?n=999999');
    assert.match(await dom('#setup-notice'),/Invalid shared settings/);
    evidence.experimentJournal='Reopened, restored, compared, exported CSV and JSON, shared without running, and cleared.';
  }
  await navigate(base+'/circuit-lab');
  await click('[data-g="bit"] [data-v="1"]');
  await click('[data-g="ab"] [data-v="X"]');
  await click('#ev');
  await select('#sh',128);
  await click('#go');
  await until(()=>js("!!document.querySelector('#hs .hist')"),'Aer teaching histogram');
  evidence.experiments.circuit=await latest('/api/circuits/measure');
  assert.equal(evidence.experiments.circuit.counts.reduce((a,b)=>a+b),128);
  await click('[data-c="replacement"]');
  assert.match(await dom('#cd'),/Representative Eve outcome/);
  await screenshot('12-circuit-teaching-result','#hs');
  if(process.env.QS_DAY12){
    await click('#go');
    await until(()=>js("!document.querySelector('#go').disabled"),'repeat circuit');
    assert.equal((await latest('/api/circuits/measure')).shots,128);
  }

  await navigate(base+'/encryption-lab');
  await until(()=>js("!document.querySelector('#gen').disabled"),'initial encryption state');
  const plaintext='Hi 🚀';
  await select('#m',plaintext);
  await click('#zm');
  await select('#nn',256);
  await click('#gen');
  await until(()=>js("document.querySelector('#km').innerText.includes('eligible for the demo')"),'candidate generation');
  await click('#en1');
  await until(()=>js("!document.querySelector('#de1').disabled"),'ciphertext');
  evidence.experiments.encryption=await latest('/api/encryption/encrypt');
  // Reload before revealing recovery to verify the cookie and cursor persist.
  await navigate(base+'/encryption-lab');
  await until(()=>js("!document.querySelector('#de1').disabled"),'session recovery on refresh');
  await click('#de1');
  await until(()=>js("document.querySelector('#rt2').innerText.includes('Round trip verified')"),'Unicode recovery');
  assert.equal(await dom('#rc'),plaintext);
  evidence.experiments.decryption=await latest('/api/encryption/decrypt');
  await screenshot('11-encryption-round-trip','#hx');
  await click('#ee');
  await click('#gen');
  await until(()=>js("document.querySelector('#rj').classList.contains('on')"),'real ineligible session');
  assert.match(await dom('#km'),/not eligible/);
  await click('#fr');
  await until(()=>js("document.querySelector('#km').innerText.includes('Generate a session')"),'clear session');
  if(process.env.QS_DAY12){
    const long='é🚀'.repeat(20);
    await size(320,844,true);
    await click('#ee');
    await click('#zm');
    await select('#nn',4096);
    await select('#m','🚀'.repeat(33));
    assert(await js("document.querySelector('#en1').disabled"));
    await select('#m',long);
    await click('#gen');
    await until(()=>js("document.querySelector('#km').innerText.includes('eligible for the demo')"),'long candidate session');
    await click('#en1');
    await until(()=>js("!document.querySelector('#de1').disabled"),'long ciphertext');
    const result=await latest('/api/encryption/encrypt');
    assert.equal(result.ciphertext_hex.length,240);
    await click('#de1');
    await until(()=>js("document.querySelector('#rt2').innerText.includes('verified')"),'long Unicode recovery');
    assert.equal(await dom('#rc'),long);
    assert.equal(await js("document.documentElement.scrollWidth"),320);
    evidence.longUnicode={bytes:120,ciphertextHexCharacters:240,recovered:true,width:320};
    await click('#fr');
    await until(()=>js("document.querySelector('#km').innerText.includes('Generate a session')"),'clear long session');
    await size(1440,1024);
  }

  await navigate(base+'/research');
  await until(()=>js("document.querySelectorAll('#cA1 .pt2').length>0"),'saved research chart');
  await click('#cA1 .lg2');
  await select('#fx','C');
  assert.equal(await js("document.querySelectorAll('#tb tr').length"),4);
  await click('#csv');
  const csv=await until(async()=>{try{return await readFile(join(downloads,'raw_trials.csv'),'utf8')}catch{return null}},'CSV download');
  assert.equal(csv.trim().split(/\r?\n/).length,306);
  evidence.csvDownloadRows=305;

  await navigate(base+'/learn');
  await click('[data-state="X1"]');
  await select('#measure-bob','X');
  for(const [index,keep] of [[0,false],[1,true],[2,false],[3,true]])await click(`[data-sift="${index}"][data-keep="${keep}"]`);
  await click('#sample-list input[value="1"]');
  await click('#verify');
  assert.match(await dom('#verify-output'),/ABORT/);
  for(const [key,val] of [['basis','same'],['qber','disturbance'],['pad','once']])await click(`[name="${key}"][value="${val}"]`);
  await click('#quiz button');
  assert.equal(await dom('#quiz-output'),'3/3 correct.');
  assert.equal(await dom('#progress-caption'),'4 of 4 lessons practiced');
  evidence.lessonProgress='4/4 lessons, 3/3 quiz';

  }
  for(const width of (process.env.QS_DAY12 ? [1024,768,390,320] : process.env.QS_DAY11 ? [1024,768,390] : [820,390])){
    await size(width,width===390?844:1000,width===390);
    for(const [route] of pages){await navigate(base+route);await layout(route,width);}
  }
  for(const [route,name] of [['/','07-home-mobile'],['/simulator','08-simulator-mobile'],['/encryption-lab','09-encryption-mobile']]){
    await navigate(base+route);
    await screenshot(name);
  }
  await click('.mb');
  assert.equal(await js("document.querySelector('.mb').getAttribute('aria-expanded')"),'true');
  await js("document.querySelector('nav a[href=\"/learn\"]').focus()");
  assert.equal(await js("document.activeElement.getAttribute('href')"),'/learn');
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  assert.equal(await js("document.querySelector('.mb').getAttribute('aria-expanded')"),'false');
  assert.equal(await js("document.activeElement.className"),'mb');
  await click('.mb');
  await click('nav a[href="/learn"]');
  await until(()=>js("location.pathname==='/learn'"),'mobile navigation');
  await js('history.back()');
  await until(()=>js("location.pathname==='/encryption-lab'"),'browser Back');
  await js('history.forward()');
  await until(()=>js("location.pathname==='/learn'"),'browser Forward');
  evidence.keyboardAndHistory = true;
  if(process.env.QS_DAY11){
    await call('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
    await navigate(base+'/');
    assert(await js("matchMedia('(prefers-reduced-motion: reduce)').matches"));
    assert(await js("[...document.querySelectorAll('svg')].filter(s=>s.querySelector('animateMotion')).every(s=>s.animationsPaused())"));
    evidence.reducedMotion=true;
    await navigate(base+'/missing-notebook-page');
    assert.match(await dom('h1'),/Page not found/);
    evidence.notFound=true;
  }
  // Missing sessions are an expected 404 after first visit and after clearing.
  const errors=evidence.network.filter(([status,url])=>!(status===404&&(url?.endsWith('/api/encryption/session')||url?.endsWith('/missing-notebook-page'))));
  assert.deepEqual(errors,[]);
  assert.deepEqual(evidence.errors,[]);
  console.log(`Chrome verified ${evidence.layouts.length} layouts; live journeys: ${Boolean(evidence.lessonProgress)}.`);
} finally {
  await writeFile(join(out,'browser-verification.json'),JSON.stringify(evidence,null,2)+'\n');
  connection?.close();
  processChrome.kill();
}
