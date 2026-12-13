import {$,$$,RM,api,reveal,toast} from './common.js';
import {DEFAULTS, configuration, record, sharedConfiguration} from './experiment-history.js';
import {settings, setupPanel} from './experiment-panel.js';
const D={eve:0,g:0,r:0,v:25,t:11,n:1024},P={ideal:[0,0,0,'Ideal channel'],eve:[50,0,0,'Interception'],noise:[0,2,2,'Hardware noise'],both:[50,2,2,'Combined']};
let ran=null,busy=false;const cfg=()=>({n:+$('#n').value,eve:+$('#eve').value,g:+$('#g').value,r:+$('#r').value,v:+$('#v').value,t:+$('#t').value,seed:$('#s').value.trim()===''?null:+$('#s').value});
const key=c=>JSON.stringify(c);
function sync(){const c=cfg();$('#eveo').textContent=c.eve+'%';$('#go').textContent=c.g+'%';$('#ro').textContent=c.r+'%';$('#vo').textContent=c.v+'%';$('#to').textContent=c.t+'%';
 let m='Custom';for(const k in P)if(P[k][0]==c.eve&&P[k][1]==c.g&&P[k][2]==c.r)m=P[k][3];$('#mo').textContent=m;$$('#ps button').forEach(b=>b.setAttribute('aria-pressed',P[b.dataset.p][3]===m));
 const cv=$('#cv');cv.classList.toggle('eon',c.eve>0);cv.classList.toggle('noisy',c.g+c.r>0);$('#et').textContent=c.eve?'intercepts ~'+c.eve+'%':'disabled';
 const bad=$('#s').value.trim()!==''&&(!/^\d+$/.test($('#s').value.trim())||c.seed>4294967295);$('#se').textContent=bad?'Seed must be a whole number from 0 to 4294967295.':'';$('#run').disabled=busy||bad;$('#rs').disabled=busy;
 const rs=$('#res');if(ran)rs.classList.toggle('stale',key(c)!==ran)}
['n','eve','g','r','v','t','s'].forEach(i=>$('#'+i).addEventListener('input',sync));
$$('#ps button').forEach(b=>b.onclick=()=>{const p=P[b.dataset.p];$('#eve').value=p[0];$('#g').value=p[1];$('#r').value=p[2];sync()});
const STG=['Prepare','Transmit','Intercept','Measure','Sift','Check','Decide'];$('#sg').innerHTML=STG.map(s=>`<span>${s}</span>`).join('');
function empty(){$('#res').innerHTML=`<div class="empty"><p class="k">Awaiting simulation</p><h3>Nothing has been measured yet.</h3><p>Choose a mode and press <b>Run simulation</b>. No numbers appear here until an experiment has run.</p></div>`}
const DEC={BELOW_THRESHOLD:['Below threshold','g','The sample error rate is under the threshold. This does not establish that the exchange was secure; further post-processing would be needed before any real key use.'],ABORT:['Exchange aborted','r','The sample error rate met or exceeded the threshold, so the exchange is aborted and candidate key values are withheld. The measurement cannot say whether an eavesdropper or hardware noise caused it.'],INCONCLUSIVE:['Inconclusive','a','There are too few verification bits or remaining candidate bits to reach a decision. Try more transmitted signals or a larger verification sample.']};
function done(x,note){const d=DEC[x.d],ab=x.d==='ABORT',q=x.q===null?'—':x.q.toFixed(2)+'%',th=x.t,W=Math.min(100,Math.max(30,th*1.6,x.q??0)),pos=x.q===null?0:Math.min(x.q/W*100,100);
 const row=(a,b,t)=>`<tr><td>${a}${t?` <span class="chip">${t}</span>`:''}</td><td>${b}</td></tr>`;
 $('#res').innerHTML=`<div class="stalebar" role="status">Configuration changed since this run. Figures below belong to the previous run.</div><div class="pan" style="background:var(--w)"><p class="k">Result · ${note}</p><p class="h" id="run-settings"></p>
 <div class="head"><div><p class="k" style="margin:0">Sample QBER</p><div class="qb" style="color:${x.d==='ABORT'?'var(--red)':x.d==='INCONCLUSIVE'?'var(--amb)':'var(--grn)'}">${q}</div></div><div><span class="chip ${d[1]}">${x.d}</span><h3 style="margin:10px 0 6px">${d[0]}</h3><p style="margin:0">${d[2]}</p><p class="h" id="result-reason"></p></div></div>
 <div class="gauge" role="img" aria-label="QBER ${q} on a 0 to ${W.toFixed(0)} percent scale, threshold ${th} percent"><i style="width:${th/W*100}%"></i><u style="left:${th/W*100}%"><b>${th}%</b></u><s id="mk"></s></div>
 <div class="fnl"><p class="k">Transmission accounting</p><div class="fr"><div class="b1" style="background:#2F5BEA;color:#fff" data-w="${x.sf/x.n*100}">sifted ${x.sf}</div><div class="hatch" style="background-color:#C9CFDA" data-w="${x.disc/x.n*100}">discarded ${x.disc}</div></div>
 <div class="fr" style="width:${x.sf/x.n*100}%;min-width:150px"><div style="background:#C98A1B;color:#fff" data-w="${x.sf?x.dis/x.sf*100:0}">disclosed ${x.dis}</div><div class="${ab||x.d==='INCONCLUSIVE'?'hatch':''}" style="${ab||x.d==='INCONCLUSIVE'?'':'background:#1F8A70;color:#fff'}" data-w="${x.sf?x.und/x.sf*100:0}">${ab?'withheld':'undisclosed'} ${x.und}</div></div><p class="h">Transmitted = sifted + discarded. Sifted = disclosed + undisclosed. ${ab?'Undisclosed positions exist mathematically but are not usable key material.':''}</p></div>
 <table class="tbl"><caption class="k" style="text-align:left">Measured in this run</caption>${row('Transmitted signals',x.n)}${row('Intercepted by Eve',x.ic,'simulator-only')}${row('Sifted bits',x.sf)}${row('Discarded bits',x.disc)}${row('Publicly disclosed (sample)',x.dis)}${row('Sample mismatches',x.mm)}${row('Undisclosed candidate positions',x.und)}${row('Sifting efficiency',x.eff.toFixed(2)+'%')}${row('Execution time',x.ms==null?'from backend':x.ms+' s')}${row('Full sifted error rate',x.fe===null?'Unavailable':x.fe.toFixed(2)+'%','private simulator diagnostic')}</table></div>`;
 const marker=$('#mk'), bars=$$('.fr div');
 const legend=document.createElement('p');
 legend.className='h run-legend';
 legend.textContent=`Sifted ${x.sf} · Discarded ${x.disc} · Disclosed ${x.dis} · ${x.d==='BELOW_THRESHOLD'?'Undisclosed':'Withheld'} ${x.und}`;
 $('.fnl').append(legend);
 requestAnimationFrame(()=>requestAnimationFrame(()=>{
   if(!marker?.isConnected)return;
   bars.forEach(e=>e.style.width=e.dataset.w+'%');
   if(x.q===null)marker.hidden=true;else marker.style.left=pos+'%';
 }))}
function running(){$('#res').innerHTML=`<div class="empty"><p class="k">Running</p><h3>Simulating quantum transmission…</h3><p>The labels above show the protocol workflow, not live progress.</p></div>`}
function fail(error){$('#res').innerHTML=`<div class="errbox" role="alert"><p class="k" style="color:var(--red)">Simulation failed</p><h3>The experiment could not be completed.</h3><p>No results were produced. Check the settings and try again.</p><button class="btn" id="rt" type="button" style="margin-top:8px">Retry</button></div>`;$('#rt').onclick=run;$('#res .errbox p:last-of-type').textContent=error.message}
function mode(m){const cv=$('#cv');cv.classList.toggle('run',m==='run');cv.classList.toggle('done',m==='done');$('#cs').textContent=m==='run'?'Running.':m==='done'?'Run complete.':'Idle.'}
function restore(c){if(busy)return;for(const [k,v] of Object.entries(c))$(k==='seed'?'#s':'#'+k).value=v??'';sync();panel.status('Original settings restored. Run simulation to measure again.');}
function show(entry,note,reason=''){
 if(busy&&note!=='Qiskit Aer')return;
 const c=entry.configuration,r=entry.measured;
 ran=key(c);
 done({n:c.n,ic:r.intercepted,sf:r.sifted,disc:r.discarded,dis:r.disclosed,und:r.undisclosed,mm:r.mismatches,q:r.qber===null?null:r.qber*100,fe:r.full_error_simulator_only===null?null:r.full_error_simulator_only*100,d:r.decision,t:c.t,ms:r.seconds.toFixed(3),eff:r.sifting_efficiency*100},note);
 $('#result-reason').textContent=reason;
 $('#run-settings').textContent=settings(c);
 panel.current(entry);
 mode('done');sync();
}
const panel=setupPanel(()=>$('#s').validity.valid&&!$('#se').textContent?cfg():null,
 entry=>{show(entry,'Saved local experiment');if(!busy)$('#res').scrollIntoView({block:'start'});},restore);
async function run(){if(busy||!configuration(cfg())||$('#se').textContent)return;const c=cfg();busy=true;panel.current(null);$('#run').textContent='Running…';sync();mode('run');running();
 try{const r=await api('/api/simulate',{signals:c.n,interception:c.eve/100,gate_noise:c.g/100,readout_noise:c.r/100,verification:c.v/100,threshold:c.t/100,seed:c.seed});
 const entry=record(c,r);
 if(!entry)throw Error('Aer returned an unreadable summary. Try the experiment again.');
 show(entry,'Qiskit Aer',r.reason);panel.save(entry);
 }catch(e){ran=null;fail(e);mode('idle')}finally{busy=false;$('#run').textContent='Run simulation';sync()}}
$('#run').onclick=run;
$('#rs').onclick=()=>{restore(DEFAULTS);panel.status('Setup reset. Recent experiments are still available.');ran=null;panel.current(null);mode('idle');empty();sync()};

const transfer=new URLSearchParams(location.search);
const shared=sharedConfiguration(transfer);
if(shared.config){restore(shared.config);$('#setup-notice').textContent='Shared settings loaded. Press Run simulation to measure.';}
else if(shared.invalid)$('#setup-notice').textContent='Invalid shared settings. Default settings are shown.';
else if(transfer.get('mode')==='eve')$('#eve').value=50;
mode('idle');empty();sync();
