import {$,$$,RM,api,reveal,toast} from './common.js';
const ev=$('#ev');if(ev)ev.onclick=()=>{const on=$('#dg').classList.toggle('eveon');ev.setAttribute('aria-pressed',on);ev.textContent='Eve intercepts: '+(on?'on':'off')};
function plot(rows){const W=560,H=270,L=44,B=34,X=x=>L+x/100*(W-L-14),Y=y=>H-B-y/30*(H-B-14);let h='';
for(let y=0;y<=30;y+=10)h+=`<line x1="${L}" x2="${W-14}" y1="${Y(y)}" y2="${Y(y)}" stroke="#1B2A4118"/><text x="${L-8}" y="${Y(y)+4}" text-anchor="end" font-family="JetBrains Mono" font-size="10" fill="#5B6578">${y}%</text>`;
[0,25,50,75,100].forEach(x=>h+=`<text x="${X(x)}" y="${H-12}" text-anchor="middle" font-family="JetBrains Mono" font-size="10" fill="#5B6578">${x}%</text>`);
h+=`<text x="${(L+W)/2}" y="${H-1}" text-anchor="middle" font-family="JetBrains Mono" font-size="9.5" fill="#5B6578">Eve interception probability</text><line x1="${L}" x2="${W-14}" y1="${Y(11)}" y2="${Y(11)}" stroke="#C98A1B" stroke-dasharray="5 4"/>`;
const percent=key=>rows.map(row=>100*row[key]);
const S=[[percent('theoretical_error'),'#1B2A41',1],[percent('mean_qber'),'#2F5BEA'],[percent('mean_full_error_simulator_only'),'#1F8A70']];
S.forEach(s=>{const p=[0,25,50,75,100].map((x,i)=>X(x)+','+Y(s[0][i])).join(' ');h+=`<polyline class="ln" pathLength="1" points="${p}" stroke="${s[1]}" ${s[2]?'stroke-dasharray="0.02 0.02" style="stroke-dashoffset:0"':''}/>`+(s[2]?'':[0,25,50,75,100].map((x,i)=>`<circle cx="${X(x)}" cy="${Y(s[0][i])}" r="4" fill="${s[1]}"><title>${x}% interception: ${s[0][i]}%</title></circle>`).join(''))});
$('#ch').innerHTML=h}
if(RM)$$('svg').forEach(s=>s.pauseAnimations&&s.pauseAnimations());

reveal();
try {
 const summary = await api('/api/research/summary');
 const rows = summary.conditions.filter(row => row.group === 'interception');
 const full = rows.find(row => row.interception === 1);
 const values = [summary.transmissions.completed, summary.paired_audits.completed,
   summary.day9_tests, full?.mean_full_error_simulator_only * 100];
 $$('.cu').forEach((node, i) => {
   if(Number.isFinite(values[i]))node.textContent = values[i].toFixed(+node.dataset.d);
 });
 if (rows.length === 5) plot(rows);
} catch {
 const note = document.createElement('p');
 note.className = 'qs-data-status';
 note.textContent = 'Saved Day 8 statistics are unavailable. Restore outputs/day8 to view measured results.';
 $('.st').after(note);
}
