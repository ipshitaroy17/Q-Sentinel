import {$,$$,RM,api,reveal,toast} from './common.js';
const tip=document.createElement('div');tip.id='tip';tip.setAttribute('role','tooltip');document.body.appendChild(tip);
function showT(e){const t=e.target.closest('.pt2');if(!t)return;tip.textContent=t.getAttribute('aria-label');const r=t.getBoundingClientRect();tip.style.left=Math.max(8,Math.min(innerWidth-270,r.left+r.width/2-90))+'px';tip.style.top=(r.top<85?r.bottom+8:r.top-58)+'px';tip.classList.add('on')}
document.addEventListener('mouseover',showT);document.addEventListener('focusin',showT);['mouseout','focusout'].forEach(n=>document.addEventListener(n,e=>{if(e.target.closest&&e.target.closest('.pt2'))tip.classList.remove('on')}));
function line(id,o){const el=$('#'+id),W=640,H=310,L=54,R=18,T=18,B=54,xs=o.xs,mn=Math.min(...xs),mx=Math.max(...xs),X=(x,i)=>L+(o.cat?i/(xs.length-1):(x-mn)/(mx-mn))*(W-L-R),Y=y=>H-B-y/o.ym*(H-B-T);
 let h=`<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${o.alt}">`;
 for(let k=0;k<=o.yt;k++){const y=o.ym*k/o.yt;h+=`<line x1="${L}" x2="${W-R}" y1="${Y(y)}" y2="${Y(y)}" stroke="#1B2A4122"/><text x="${L-8}" y="${Y(y)+4}" text-anchor="end" font-family="JetBrains Mono" font-size="11" fill="#5B6578">${o.yf(y)}</text>`}
 xs.forEach((x,i)=>h+=`<text x="${X(x,i)}" y="${H-B+20}" text-anchor="middle" font-family="JetBrains Mono" font-size="11" fill="#5B6578">${o.xf(x)}</text>`);
 h+=`<text x="${(L+W-R)/2}" y="${H-10}" text-anchor="middle" font-family="JetBrains Mono" font-size="11.5" fill="#1B2A41">${o.xl}</text><text transform="translate(14 ${(T+H-B)/2}) rotate(-90)" text-anchor="middle" font-family="JetBrains Mono" font-size="11.5" fill="#1B2A41">${o.yl}</text>`;
 if(o.th)h+=`<line x1="${L}" x2="${W-R}" y1="${Y(o.th)}" y2="${Y(o.th)}" stroke="#C98A1B" stroke-width="1.5" stroke-dasharray="5 4"/><text x="${W-R-4}" y="${Y(o.th)-6}" text-anchor="end" font-family="JetBrains Mono" font-size="11" fill="#C98A1B">${o.th}% illustrative threshold</text>`;
 o.s.forEach((s,k)=>{const p=xs.map((x,i)=>X(x,i)+','+Y(s.y[i])).join(' ');h+=`<g class="sr" data-s="${k}">`+(s.d?`<polyline class="dl" points="${p}" stroke="${s.c}"/>`:`<polyline class="ln" pathLength="1" points="${p}" stroke="${s.c}"/>`);
   if(s.ci) h+=xs.map((x,i)=>{
     const {low,high}=s.ci[i], px=X(x,i);
     if (!Number.isFinite(low)||!Number.isFinite(high)) return '';
     return `<path d="M${px-4} ${Y(low)}h8 M${px} ${Y(low)}V${Y(high)} M${px-4} ${Y(high)}h8" stroke="${s.c}" fill="none"/>`;
   }).join('');
   h+=(s.d?'':xs.map((x,i)=>{
     const ci=s.ci?.[i], interval=ci&&Number.isFinite(ci.low)&&Number.isFinite(ci.high)?` · 95% CI ${o.yf(ci.low)} to ${o.yf(ci.high)}`:'';
     return `<circle class="pt2" tabindex="0" cx="${X(x,i)}" cy="${Y(s.y[i])}" r="5" fill="${s.c}" aria-label="${s.n} at ${o.xf(x)}: ${o.yf(s.y[i])}${interval}"/>`;
   }).join(''))+'</g>'});
 h+='</svg>';
 h+=`<div class="lgd">${o.s.map((s,k)=>`<button type="button" class="lg2" data-s="${k}" aria-pressed="true"><i style="background:${s.c}${s.d?';opacity:.6':''}"></i>${s.n}</button>`).join('')}</div><details class="dt"><summary>View data table</summary><div class="ov"><table class="dtb"><tr><th>${o.xl}</th>${o.s.map(s=>`<th>${s.n}</th>`).join('')}</tr>${xs.map((x,i)=>`<tr><td>${o.xf(x)}</td>${o.s.map(s=>`<td>${o.yf(s.y[i])}</td>`).join('')}</tr>`).join('')}</table></div></details>`;
 el.innerHTML=h;el.querySelectorAll('.lg2').forEach(b=>b.onclick=()=>{const on=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',on);el.querySelector(`.sr[data-s="${b.dataset.s}"]`).classList.toggle('off',!on)})}
function bars(id,items,max,f=v=>v){$('#'+id).innerHTML=items.map(i=>`<div class="br ${i.ph?'ph':''}"><div class="l"><span>${i.l}</span><span>${i.ph?'loads from saved file':f(i.v)}</span></div><div class="t"><i style="--w:${i.ph?100:i.v/max*100}%;background:${i.c||'#2F5BEA'}"></i></div></div>`).join('')}

const pc = v => v.toFixed(2)+'%', blue='#2F5BEA', green='#1F8A70', amber='#C98A1B';
const val = (record,field,scale=1) => record[field] === '' || record[field] == null ? NaN : Number(record[field])*scale;
const values = (rows,field,scale=1) => rows.map(row=>val(row,field,scale));
const unavailable = (ids, name) => ids.forEach(id=>{
  const text = document.createElement('p');
  text.className = 'qs-note';
  text.textContent = `Saved ${name} data is unavailable. Restore the matching file in outputs/day8 and reload.`;
  $('#'+id).replaceChildren(text);
});
const load = async (name,ids) => {
  try {
    const dataset = await api('/api/research/'+name);
    if (!dataset.rows.length) throw Error();
    return dataset.rows;
  } catch {unavailable(ids,name);return [];}
};
const datasetJobs = [
 ['interception',['cA1','cA2']],['noise',['cB1','cB2']],['combined',['cC1']],
 ['sample-size',['cD1','cD2']],['performance',['cE1']],
];
const [I,N,C,S,P] = await Promise.all(datasetJobs.map(([name,ids])=>load(name,ids)));
function drawQber(id, rows, xfield, xlabel, includeTheory) {
  if(!rows.length)return;
  const ci = rows.map(row=>({low:val(row,'mean_qber_ci95_low',100), high:val(row,'mean_qber_ci95_high',100)}));
  const series = [
    {n:'Mean public sample QBER · 95% CI',c:blue,y:values(rows,'mean_qber',100),ci},
    {n:'Full sifted error · simulator only',c:green,y:values(rows,'mean_full_error_simulator_only',100)},
  ];
  if(includeTheory) series.unshift({n:'Theory p/4',c:'#1B2A41',d:1,y:values(rows,'theoretical_error',100)});
  line(id,{xs:values(rows,xfield,100),ym:Math.max(30,Math.ceil(Math.max(...ci.map(x=>x.high).filter(Number.isFinite))/5)*5),
    yt:6,yf:pc,xf:x=>x+'%',xl:xlabel,yl:'Error rate',th:val(rows[0],'threshold',100),
    alt:'Mean public sample QBER, 95% confidence intervals and full sifted error',s:series});
}
drawQber('cA1',I,'interception','Eve interception probability',true);
drawQber('cB1',N,'gate_depolarizing','Gate and readout noise',false);
function drawAbort(id, rows, field, suffix) {
  if (!rows.length) return;
  bars(id, rows.map(row=>({l:`${val(row,field,100)}% ${suffix} · ${Number(row.abort_count)}/${Number(row.completed)}`,
    v:val(row,'abort_frequency',100),c:blue})),100,pc);
  const note=document.createElement('p');note.className='h';note.textContent='Wilson intervals are available in the corresponding downloaded summary.';
  $('#'+id).append(note);
}
drawAbort('cA2',I,'interception','interception');
drawAbort('cB2',N,'gate_depolarizing','noise');
const detail = [[I.find(r=>+r.interception===0),'Ideal channel'],[I.find(r=>+r.interception===.5),'50% interception'],
  [N.find(r=>+r.gate_depolarizing===.10),'10% noise only']];
if(detail.every(([row])=>row))bars('cB3',detail.map(([row,l])=>({l,v:val(row,'abort_frequency',100),c:amber})),100,pc);
else unavailable(['cB3'],'comparison');
if(C.length&&I.length) {
 const joined=C.flatMap(row=>{
   const p=val(row,'interception',100), baseline=I.find(r=>+r.interception===+row.interception);
   return [{l:p+'% interception · 2% noise',v:val(row,'mean_qber',100),c:amber},
     ...(baseline?[{l:p+'% interception · ideal gates',v:val(baseline,'mean_qber',100),c:blue}]:[])];
 });
 bars('cC1',joined,Math.max(30,...joined.map(x=>x.v)),pc);
} else unavailable(['cC1'],'combined comparison');
if(S.length){
 bars('cD1',S.map(row=>({l:Number(row.requested_size)+' disclosed bits',v:val(row,'mean_absolute_error',100),c:blue})),15,v=>v.toFixed(2)+' pp');
 bars('cD2',S.map(row=>({l:Number(row.requested_size)+' disclosed bits',v:val(row,'mean_remaining_bits'),c:green})),270,v=>v.toFixed(2));
}
if(P.length)line('cE1',{xs:values(P,'signals'),cat:1,ym:Math.max(2,...values(P,'mean_seconds')),yt:4,
 yf:v=>v.toFixed(2)+' s',xf:v=>v,xl:'Transmitted signals',yl:'Mean runtime',alt:'Mean local Aer runtime',
 s:[{n:'Mean runtime',c:blue,y:values(P,'mean_seconds')}]});

const rows = [[I,'A'],[N,'B'],[C,'C']].flatMap(([data,group])=>data.map(row=>({
  group, eve:val(row,'interception',100), noise:val(row,'gate_depolarizing',100),
  q:val(row,'mean_qber',100), f:val(row,'mean_full_error_simulator_only',100),
  a:Number(row.abort_count), n:Number(row.completed),
})));
const columns=[['group','Experiment'],['eve','Interception %'],['noise','Noise %'],['q','Sample QBER %'],['f','Full error %'],['a','Aborts']];
let sorting='group', descending=false;
function table(){
 const view=rows.filter(r=>$('#fx').value==='all'||$('#fx').value===r.group);
 view.sort((a,b)=>(typeof a[sorting]==='string'?a[sorting].localeCompare(b[sorting]):a[sorting]-b[sorting])*(descending?-1:1));
 $('#tb').innerHTML='<tr>'+columns.map(([key,label])=>`<th scope="col" aria-sort="${sorting===key?(descending?'descending':'ascending'):'none'}"><button type="button" data-sort="${key}">${label}</button></th>`).join('')+'</tr>'+view
   .map(r=>`<tr><td>${r.group}</td><td>${r.eve}</td><td>${r.noise}</td><td>${r.q.toFixed(2)}</td><td>${r.f.toFixed(2)}</td><td>${r.a}/${r.n}</td></tr>`).join('');
}
$('#tb').onclick=e=>{const key=e.target.dataset.sort;if(key){descending=key===sorting&&!descending;sorting=key;table();$('[data-sort="'+key+'"]').focus()}};
$('#fx').onchange=table;
table();
const download = name => {location.href='/api/research/download/'+encodeURIComponent(name)};
$('#csv').onclick=()=>download('raw_trials.csv');
$('#jsn').onclick=()=>download('day8_results.json');
const figureMap={cA1:'interception_mean_qber',cB1:'noise_mean_qber',cE1:'transmission_runtime'};
$$('.fdl button').forEach(button=>button.onclick=()=>download(figureMap[button.dataset.f]+'.'+button.dataset.k));
reveal();
try {
 const result=await api('/api/research/summary');
 const stats=[result.transmissions.completed,result.paired_audits.completed,I[0]?.completed,result.transmissions.failed];
 $$('.cu').forEach((node,index)=>{if(stats[index]!=null)node.textContent=Number(stats[index]).toString()});
 for (const name of result.artifacts){
   const li=document.createElement('li'),a=document.createElement('a');
   a.href='/api/research/download/'+encodeURIComponent(name);
   a.textContent=name;
   li.append(a);$('#fl').append(li);
 }
} catch {unavailable(['fl'],'benchmark manifest');}
