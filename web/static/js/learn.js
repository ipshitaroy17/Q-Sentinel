import {$,$$} from './common.js';

const done = new Set();
function complete(name) {
  done.add(name);
  $('#lesson-progress').value = done.size;
  $('#progress-caption').textContent = `${done.size} of 4 lessons practiced`;
}

const states = {
  'Z0':['|0⟩','Start in |0⟩','+Z'], 'Z1':['|1⟩','Apply X to |0⟩','−Z'],
  'X0':['|+⟩','Apply H to |0⟩','+X'], 'X1':['|−⟩','Apply X, then H','−X'],
};
$$('[data-state]').forEach(button=>button.onclick=()=>{
  const [ket,gates,coordinate] = states[button.dataset.state];
  $$('[data-state]').forEach(node=>node.setAttribute('aria-pressed',node===button));
  $('#prepared-state').textContent=`${ket} · ${gates} · ${coordinate}`;
  const point={'Z0':[130,18],'Z1':[130,110],'X0':[220,64],'X1':[40,64]}[button.dataset.state];
  $('#study-dot').setAttribute('cx',point[0]);
  $('#study-dot').setAttribute('cy',point[1]);
  $('#lesson-circuit').href='/circuit-lab?state='+button.dataset.state;
  complete('prepare');
});

function measure(){
  const same=$('#measure-source').value===$('#measure-bob').value;
  const eve=$('#measure-eve').checked;
  const zero=same&&!eve?100:50;
  $('#prob-zero').value=zero;
  $('#prob-one').value=100-zero;
  $('#measure-output').textContent=`P(0) = ${zero}% · P(1) = ${100-zero}%`;
  complete('measure');
}
for (const id of ['#measure-source','#measure-bob','#measure-eve'])$(id).onchange=measure;

const signals = [{a:'Z',b:'X',bit:0},{a:'X',b:'X',bit:1},{a:'X',b:'Z',bit:1},{a:'Z',b:'Z',bit:0}];
const answers = new Map();
$$('[data-sift]').forEach(button=>button.onclick=()=>{
  const index=+button.dataset.sift, signal=signals[index], keep=button.dataset.keep==='true';
  if (keep!==(signal.a===signal.b)) {
    $('#sift-output').textContent='Try again. Retain a signal only when Alice and Bob used the same basis.';
    return;
  }
  answers.set(index,keep);
  button.parentElement.querySelectorAll('button').forEach(node=>node.disabled=true);
  const result=signals.filter((_,i)=>answers.get(i)===true).map(signal=>signal.bit).join('');
  $('#sift-output').textContent=`${answers.size}/4 checked. Sifted bits: ${result||'—'}`;
  if (answers.size===4) complete('sift');
});

$('#verify').onclick=()=>{
  const bits=[[1,1],[0,1],[0,0],[1,1],[0,0],[1,1]];
  const selected=$$('#sample-list input:checked').map(node=>+node.value);
  const mismatches=selected.filter(i=>bits[i][0]!==bits[i][1]).length;
  const remaining=bits.length-selected.length;
  const metrics = selected.length ? `${mismatches}/${selected.length} = ${(100*mismatches/selected.length).toFixed(1)}% QBER` : 'No sample QBER';
  const decision=!selected.length||!remaining?'INCONCLUSIVE':mismatches/selected.length>=.11?'ABORT':'BELOW_THRESHOLD';
  $('#verify-output').textContent=`${metrics}. ${selected.length} disclosed and removed, ${remaining} undisclosed. ${decision}.`;
  if (selected.length&&remaining) complete('verify');
};

$('#quiz').onsubmit=event=>{
  event.preventDefault();
  const form=new FormData(event.target);
  const score=Number(form.get('basis')==='same')+Number(form.get('qber')==='disturbance')+Number(form.get('pad')==='once');
  $('#quiz-output').textContent=score===3?'3/3 correct.':`${score}/3 correct. Review basis matching, how QBER flags disturbance, and pad reuse.`;
};
