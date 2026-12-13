import {$} from './common.js';
const X={m:[0,1,0,0,1,0,0,0],k:[1,0,1,1,0,0,1,0]};
function xo(){const c=X.m.map((b,i)=>b^X.k[i]),r=c.map((b,i)=>b^X.k[i]),bt=(l,a,t)=>`<span>${l}</span>`+a.map((v,i)=>`<button type="button" data-t="${t}" data-i="${i}" aria-label="${l} bit ${i+1}: ${v}">${v}</button>`).join(''),ot=(l,a,cl)=>`<span>${l}</span>`+a.map(v=>`<div class="o ${cl}">${v}</div>`).join('');
 $('#xo').innerHTML=bt('message',X.m,'m')+bt('toy key',X.k,'k')+ot('⊕ output',c,'')+ot('⊕ again',r,'r');
 $('#xc').textContent='Output: '+c.join('')+'. Applying the same key again gives '+r.join('')+(r.join('')===X.m.join('')?', the original message.':'.')}
$('#xo').onclick=e=>{const b=e.target.closest('button[data-t]');if(b){X[b.dataset.t][+b.dataset.i]^=1;xo()}};

xo();
