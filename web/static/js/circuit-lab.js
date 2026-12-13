import {$,$$,RM,api,reveal,toast} from './common.js';
const S={bit:0,ab:'Z',bb:'Z',eb:'Z',ev:false};
const starter=new URLSearchParams(location.search).get('state');
if(starter&&/^[ZX][01]$/.test(starter)){S.ab=S.bb=starter[0];S.bit=Number(starter[1]);}
const ket=()=>S.ab==='Z'?(S.bit?'|1⟩':'|0⟩'):(S.bit?'|−⟩':'|+⟩');
const XYZ=(b,a)=>a==='Z'?[0,0,b?-1:1]:[b?-1:1,0,0];
function probs(){const m=S.ab===S.bb;if(S.ev&&S.eb!==S.ab)return[.5,.5,'Eve measured in the wrong basis, so her result is random and the state she resends is unrelated to Alice\'s. Bob sees a coin flip.'];
 if(m)return S.bit?[0,1,'Bases match: the outcome is certain under ideal conditions.']:[1,0,'Bases match: the outcome is certain under ideal conditions.'];return[.5,.5,'Bases differ: equal chance of 0 and 1. This position would be discarded in sifting.']}
const KX={'|0⟩':'= 1·|0⟩ + 0·|1⟩','|1⟩':'= 0·|0⟩ + 1·|1⟩','|+⟩':'= (|0⟩ + |1⟩)/√2','|−⟩':'= (|0⟩ − |1⟩)/√2'};
/* Bloch */
let cur=[0,0,1],tgt=[0,0,1],yaw=-.6;const P=.4,R=130,cx=220,cy=200;
const pr=(x,y,z)=>{const a=x*Math.cos(yaw)-y*Math.sin(yaw),b=x*Math.sin(yaw)+y*Math.cos(yaw);return[cx+R*a,cy-R*(z*Math.cos(P)+b*Math.sin(P))]};
const T=(t,x,y,z,o={})=>{const[p,q]=pr(x,y,z);return`<text x="${p+(o.dx||0)}" y="${q+(o.dy||0)}" text-anchor="${o.a||'middle'}" font-family="JetBrains Mono" font-size="${o.s||13}" fill="${o.c||'#1B2A41'}">${t}</text>`};
const L=(a,b,st,w=1,d='')=>{const[p,q]=pr(...a),[r,s]=pr(...b);return`<line x1="${p}" y1="${q}" x2="${r}" y2="${s}" stroke="${st}" stroke-width="${w}" ${d?`stroke-dasharray="${d}"`:''}/>`};
function draw(){let h=`<circle cx="${cx}" cy="${cy}" r="${R}" fill="#FBF8F1" stroke="#1B2A41"/>`;
 const ring=(f,st,d)=>{let p=[];for(let t=0;t<=72;t++)p.push(pr(...f(t/72*Math.PI*2)).map(v=>v.toFixed(1)).join(','));return`<polyline points="${p.join(' ')}" fill="none" stroke="${st}" ${d?`stroke-dasharray="${d}"`:''}/>`};
 h+=ring(a=>[Math.cos(a),Math.sin(a),0],'#1B2A4199')+ring(a=>[Math.cos(a),0,Math.sin(a)],'#1B2A4144','3 4')+ring(a=>[0,Math.cos(a),Math.sin(a)],'#1B2A4144','3 4');
 h+=L([-1.25,0,0],[1.25,0,0],'#5B6578')+L([0,-1.25,0],[0,1.25,0],'#5B6578')+L([0,0,-1.25],[0,0,1.25],'#5B6578');
 h+=T('X',1.38,0,0,{c:'#5B6578'})+T('Y',0,1.38,0,{c:'#5B6578'})+T('Z',0,0,1.4,{c:'#5B6578',dy:-4});
 const ba=S.bb==='Z'?[[0,0,1.12],[0,0,-1.12]]:[[1.12,0,0],[-1.12,0,0]];h+=L(ba[0],ba[1],'#C98A1B',3,'7 5');
 h+=T('|0⟩',0,0,1.12,{dy:-8,dx:18})+T('|1⟩',0,0,-1.12,{dy:16,dx:18})+T('|+⟩',1.12,0,0,{dy:-8,dx:14})+T('|−⟩',-1.12,0,0,{dy:-8,dx:-14});
 if(S.ev&&S.eb!==S.ab)[0,1].forEach(b=>{const[p,q]=pr(...XYZ(b,S.eb));h+=`<circle cx="${p}" cy="${q}" r="8" fill="none" stroke="#C0392B" stroke-width="1.5" stroke-dasharray="3 3"/>`});
 const[o,r]=pr(0,0,0),[p,q]=pr(...cur);h+=`<line x1="${o}" y1="${r}" x2="${p}" y2="${q}" stroke="#2F5BEA" stroke-width="3.5"/><circle cx="${p}" cy="${q}" r="8" fill="#F2C14E" stroke="#1B2A41" stroke-width="1.5"/>`;$('#bl').innerHTML=h}
let motion;function fly(){const k=RM?1:.13;let d=0;for(let i=0;i<3;i++){cur[i]+=(tgt[i]-cur[i])*k;d+=Math.abs(tgt[i]-cur[i])}draw();if(d>.004)motion=requestAnimationFrame(fly);else{cur=tgt.slice();draw()}}
let dx=null;const bl=$('#bl');bl.onpointerdown=e=>{dx=e.clientX;bl.setPointerCapture(e.pointerId)};bl.onpointermove=e=>{if(dx!==null){yaw+=(e.clientX-dx)*.012;dx=e.clientX;draw()}};bl.onpointerup=bl.onpointercancel=()=>dx=null;
bl.onkeydown=e=>{if(e.key==='ArrowLeft'){yaw-=.12;draw()}if(e.key==='ArrowRight'){yaw+=.12;draw()}};$('#rv').onclick=()=>{yaw=-.6;draw()};
/* Circuit */
let tab='a';
let diagram = null;
const gates=()=>diagram?.gates.a?.map(g=>g.toUpperCase())??[];
const request=()=>({bit:S.bit,alice:S.ab,bob:S.bb,eve:S.ev?S.eb:null});
function cir(){const ops=diagram?.gates[tab],g=ops?.filter(x=>x!=='measure').map(x=>x.toUpperCase())??[],meas=ops?.includes('measure');
 if(!ops){$('#ci').replaceChildren();$('#cd').textContent=tab==='a'?'Preparing the circuit…':'Run the teaching experiment to observe a representative measurement branch.';return}
 let h=`<line x1="64" y1="52" x2="470" y2="52" stroke="#1B2A41" stroke-width="1.5"/><text x="8" y="57" font-family="JetBrains Mono" font-size="14" fill="#1B2A41">q₀ |0⟩</text>`;
 g.forEach((n,i)=>{const x=110+i*80;h+=`<g class="gt" style="animation-delay:${i*.18}s"><rect x="${x}" y="30" width="44" height="44" fill="${n==='H'?'#F2C14E':'#fff'}" stroke="${n==='X'?'#2F5BEA':'#1B2A41'}" stroke-width="2"/><text x="${x+22}" y="58" text-anchor="middle" font-family="JetBrains Mono" font-weight="500" font-size="20" fill="#1B2A41">${n==='BARRIER'?'⋮':n}</text></g>`});
 if(ops&&!g.length&&!meas)h+=`<text x="260" y="40" text-anchor="middle" font-family="JetBrains Mono" font-size="12" fill="#5B6578">no gate (state stays |0⟩)</text>`;
 if(meas){const x=110+g.length*80;h+=`<g class="gt" style="animation-delay:${g.length*.18}s"><rect x="${x}" y="30" width="44" height="44" fill="#fff" stroke="#1F8A70" stroke-width="2"/><path d="M${x+8} 62a14 14 0 0 1 28 0" fill="none" stroke="#1B2A41" stroke-width="1.5"/><path d="M${x+22} 62l9-16" stroke="#1B2A41" stroke-width="1.5"/></g><path d="M${x+44} 50h${470-x-44}M${x+44} 55h${470-x-44}" stroke="#1F8A70" stroke-width="1.2"/><text x="472" y="57" font-family="JetBrains Mono" font-size="13" fill="#1F8A70">c₀</text>`}
 if(!RM)h+=`<circle class="trv" cx="70" cy="52" r="5" fill="#2F5BEA"/>`;$('#ci').innerHTML=h;
 $('#cd').textContent='Qiskit instructions: '+(ops.join(' → ')||'no gates')+(diagram.replacement&&tab!=='a'?' · Representative Eve outcome '+diagram.eve_outcome+', replacement '+diagram.replacement:'');
 const chain=[ '|0⟩' ];let s0=[0,S.ab];let st='|0⟩',steps=['|0⟩'];if(S.bit){st='|1⟩';steps.push('X',st)}if(S.ab==='X'){st=S.bit?'|−⟩':'|+⟩';steps.push('H',st)}
 const pr_=diagram?.theory??probs();
 if(tab==='b'&&S.ev)$('#eq').textContent=`Across Eve’s possible outcomes, Bob gets P(0) = ${pr_[0]}, P(1) = ${pr_[1]}. Alice starts in ${ket()}.`;
 else if(tab==='replacement')$('#eq').textContent=`Eve prepared ${diagram.replacement} after observing bit ${diagram.eve_outcome}.`;
 else $('#eq').innerHTML=tab==='b'?`<b>P(0)</b> = |⟨${S.bb==='Z'?'0':'+'}|ψ⟩|² = ${pr_[0]}<br><b>P(1)</b> = |⟨${S.bb==='Z'?'1':'−'}|ψ⟩|² = ${pr_[1]}<br>ψ = ${ket()} ${KX[ket()]}`:`${steps.join(' → ')}<br>${ket()} ${KX[ket()]}<br><span style="color:#5B6578">H² = I, X|0⟩ = |1⟩, H|0⟩ = |+⟩, H|1⟩ = |−⟩</span>`}
/* Update */
function upd(){$$('.seg[data-g]').forEach(g=>g.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(S[g.dataset.g]==b.dataset.v))));
 $$('[data-g=eb] button').forEach(b=>b.disabled=!S.ev);$('[data-c=e]').disabled=!S.ev;$('[data-c=replacement]').disabled=!S.ev;if(!S.ev&&['e','replacement'].includes(tab))tab='a';$$('.tabs button').forEach(b=>b.setAttribute('aria-selected',b.dataset.c===tab));
 $('#ks').textContent=ket();$('#kx').textContent=ket()+' '+KX[ket()];tgt=XYZ(S.bit,S.ab);const pb=probs(),m=S.ab===S.bb;
 $('#cm').textContent=S.ev&&S.eb!==S.ab?'Eve in wrong basis · random':m?'Bases match · deterministic':'Bases differ · 50 / 50';$('#cm').className='chip '+(S.ev&&S.eb!==S.ab?'r':m?'g':'a');
 $('#p0').textContent=(pb[0]*100)+'%';$('#p1').textContent=(pb[1]*100)+'%';$('#b0').style.width=pb[0]*100+'%';$('#b1').style.width=pb[1]*100+'%';$('#pn').textContent=pb[2];
 $('#hs').innerHTML=`<p class="h" style="margin-top:16px">Awaiting a teaching experiment. Nothing has been sampled yet.</p>`;cir();cancelAnimationFrame(motion);fly()}
$$('.seg[data-g] button').forEach(b=>b.onclick=()=>{const k=b.parentElement.dataset.g;S[k]=k==='bit'?+b.dataset.v:b.dataset.v;refresh()});
$('#ev').onchange=e=>{S.ev=e.target.checked;refresh()};$$('.tabs button').forEach(b=>b.onclick=()=>{tab=b.dataset.c;$$('.tabs button').forEach(t=>t.setAttribute('aria-selected',t.dataset.c===tab));cir()});

let revision = 0, measuring = false;
async function refresh() {
 const version = ++revision;
 diagram = null;
 upd();
 $('#ts').href = S.ev ? '/simulator?mode=eve' : '/simulator';
 try {
   const result = await api('/api/circuits/prepare', request());
   if (version !== revision) return;
   diagram = result;
   cir();
 } catch (error) {
   if (version === revision) $('#cd').textContent = error.message;
 }
}
$('#go').onclick = async () => {
 if (measuring) return;
 const version = revision, config = {...request(), shots:+$('#sh').value};
 const button = $('#go');
 measuring = button.disabled = true;
 button.textContent = 'Sampling…';
 try {
   const result = await api('/api/circuits/measure', config);
   if (version !== revision) return;
   diagram = result;
   cir();
   const [zero, one] = result.counts, n = result.shots;
   const pct = count => (100*count/n).toFixed(1);
   $('#hs').innerHTML = `<p class="k">Aer observations · ${n} trials</p><div class="hist" role="img" aria-label="${zero} zeros and ${one} ones in ${n} teaching shots"><div><i data-h="${pct(zero)}"></i>${zero} · ${pct(zero)}%<br>0</div><div><i data-h="${pct(one)}"></i>${one} · ${pct(one)}%<br>1</div></div><p class="cap">Ideal theory: P(0) = ${(100*result.theory[0]).toFixed(1)}%, P(1) = ${(100*result.theory[1]).toFixed(1)}%.</p><details><summary>How these teaching trials work</summary><p>Each trial prepares a fresh signal and measures once per participant. When enabled, Eve measures and resends independently on every trial. The circuit panel shows one observed branch.</p></details>`;
   requestAnimationFrame(()=>requestAnimationFrame(()=>$$('.hist i').forEach(i=>i.style.height=i.dataset.h*1.45+'px')));
 } catch (error) {
   if (version === revision) $('#hs').textContent = error.message;
 } finally {
   measuring = button.disabled = false;
   button.textContent = 'Run teaching experiment';
 }
};
$('#sh').onchange=()=>{revision++;$('#hs').textContent='Shot count changed. Run a new teaching experiment.'};
$('#hs').setAttribute('aria-live','polite');
reveal();
refresh();
