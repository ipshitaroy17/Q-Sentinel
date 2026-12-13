import {$,$$,RM,api,toast,reveal} from './common.js';
import './xor.js';

const encoder = new TextEncoder();
let state = null, last = null, manual = false, busy = false, pending = null, sentText = null;
const path = '/api/encryption/';
const reasons = {
  EVE_ENABLED: 'Eve enabled', NON_IDEAL_BACKEND: 'Hardware noise enabled',
  ABORT: 'Audit aborted', INCONCLUSIVE: 'Audit inconclusive',
  KEY_MISMATCH: 'Candidate bits disagree', INSUFFICIENT_BITS: 'Insufficient candidate bits',
  NO_SESSION: 'Session missing or expired', DUPLICATE_REQUEST: 'Conflicting request',
};

function reject(error) {
  $('#rt').textContent = reasons[error.code] || 'Request declined';
  const guidance = error.code === 'INSUFFICIENT_BITS' ? ' Shorten the message or generate a larger session.' :
    error.code === 'NO_SESSION' ? ' A fresh session requires an explicit Generate action.' : '';
  $('#rb').textContent = error.message + guidance;
  $('#rj').classList.add('on');
  if (error.code === 'NO_SESSION') {
    state = null;
    resetOutput();
    renderKey();
  }
}

function counts() {
  const bytes = encoder.encode($('#m').value).length, bits = bytes * 8;
  const estimate = Math.max(64, Math.min(4096, Math.ceil(bits / .375 * 1.25)));
  $('#cb').textContent = bytes;
  $('#ck').textContent = bits;
  $('#ce').textContent = estimate;
  if (!manual) $('#nn').value = estimate;
  $('#mh').textContent = bytes > 128 ? 'Shorten the message to 128 UTF-8 bytes.' :
    'English, Unicode and emoji all work. Demo limit: 128 UTF-8 bytes.';
  $('#gen').disabled = busy || bytes > 128;
  $('#en1').disabled = busy || !bytes || bytes > 128 || sentText === $('#m').value;
  $('#de1').disabled = busy || !last;
  $('#fr').disabled = busy;
  $('#cp').disabled = !last;
}

function resetOutput() {
  last = null;
  for (const id of ['#v1','#v2','#v4','#v6']) $(id).textContent = '—';
  $('#hx').textContent = 'Not encrypted yet.';
  $('#rc').textContent = 'Not decrypted yet.';
  $('#rt2').textContent = 'Round trip: pending';
  $('#rt2').className = 'chip';
}

function renderKey() {
  if (!state) {
    $('#km').textContent = 'Generate a session to see the measured bit counts.';
    $('#el').replaceChildren();
    counts();
    return;
  }
  const {signals, sifted, disclosed, initial, consumed, unused, decision, eligible, qber} = state;
  const color = {BELOW_THRESHOLD:'g', ABORT:'r', INCONCLUSIVE:'a'}[decision];
  const rows = [['Transmitted signals',signals],['Sifted bits',sifted],['Publicly disclosed',disclosed],
    ['Initial undisclosed bits',initial],['Consumed',consumed],['Unused eligible bits',unused],
    ['Sample QBER',qber===null?'Unavailable':(100*qber).toFixed(2)+'%']];
  $('#km').innerHTML = `<p><span class="chip ${color}">${decision}</span> <span class="chip ${eligible?'g':'r'}">${eligible?'eligible for the demo':'not eligible'}</span></p>
    <table class="tbl">${rows.map(([label,value])=>`<tr><th scope="row">${label}</th><td>${value}</td></tr>`).join('')}</table>
    <div class="bar" aria-hidden="true"><div style="background:#C98A1B;color:#fff" data-w="${sifted?disclosed/sifted*100:0}">disclosed</div><div style="background:#2F5BEA;color:#fff" data-w="${sifted?consumed/sifted*100:0}">used</div><div style="background:#1F8A70;color:#fff" data-w="${sifted?unused/sifted*100:0}">unused</div></div>`;
  requestAnimationFrame(()=>requestAnimationFrame(()=>$$('.bar div').forEach(node=>node.style.width=node.dataset.w+'%')));
  const checks = [[!state.eve,'Eve disabled'],[!state.noise,'Hardware noise disabled'],
    [decision==='BELOW_THRESHOLD','Audit below threshold'],
    [eligible,'Eligible matching bits · simulator check'],
    [eligible && unused>=encoder.encode($('#m').value).length*8,'Enough eligible bits for this message']];
  $('#el').innerHTML = checks.map(([pass,label])=>
    `<li class="${pass?'ok':'no'}"><b>${pass?'✓ pass':'✗ fail'}</b><span>${label}</span></li>`).join('');
  counts();
}

function flash(nodes) {
  if (RM) return;
  nodes.forEach((n,i)=>setTimeout(()=>$('#n'+n).classList.add('lit'), i*170));
  setTimeout(()=>$$('.nd.lit').forEach(node=>node.classList.remove('lit')), nodes.length*170+260);
}

function command(button, work) {
  button.onclick = async () => {
    if (busy) return;
    busy = true;
    $('#rj').classList.remove('on');
    counts();
    try { await work(); }
    catch (error) { reject(error); }
    finally { busy = false; counts(); }
  };
}

command($('#gen'), async () => {
  const input = {signals:+$('#nn').value,eve:$('#ee').checked,noise:$('#en').checked};
  const label = $('#gen').textContent;
  $('#gen').textContent = 'Simulating BB84 session…';
  try {
    state = await api(path+'session', input);
    pending = sentText = null;
    resetOutput();
    renderKey();
    if (!state.eligible) reject({
      code: state.rejection,
      message: 'The measured audit and selected conditions do not permit message encryption.',
    });
  } finally {$('#gen').textContent = label;}
});

command($('#en1'), async () => {
  const text = $('#m').value;
  if (text === sentText) return;
  if (pending?.message !== text) pending = {message:text, request_id:crypto.randomUUID()};
  const result = await api(path+'encrypt', pending);
  sentText = text;
  pending = null;
  state = result.state;
  resetOutput();
  last = result;
  $('#v1').textContent = text;
  const bytes = [...encoder.encode(text)];
  $('#v2').textContent = bytes.slice(0,3).map(v=>v.toString(2).padStart(8,'0')).join(' ')+(bytes.length>3?' …':'');
  $('#v4').textContent = $('#hx').textContent = result.ciphertext_hex;
  flash([1,2,3,4]);
  renderKey();
});

command($('#de1'), async () => {
  if (!last) return;
  const result = await api(path+'decrypt', {message_id:last.message_id});
  $('#v6').textContent = $('#rc').textContent = result.recovered;
  $('#rt2').textContent = result.verified ? 'Round trip verified: recovered text equals the original' : 'Round trip failed';
  $('#rt2').className = 'chip '+(result.verified?'g':'r');
  flash([4,5,6]);
});

command($('#fr'), async () => {
  await api(path+'session', undefined, 'DELETE');
  state = pending = sentText = null;
  resetOutput();
  renderKey();
  toast('Session cleared. Generate fresh candidate material.');
});

$('#cp').onclick = async () => {
  try { await navigator.clipboard.writeText(last.ciphertext_hex); toast('Ciphertext copied.'); }
  catch {toast('Clipboard unavailable. Select and copy the hexadecimal text.');}
};
$('#m').oninput = renderKey;
for(const [id,on] of [['#za',false],['#zm',true]])$(id).onclick = () => {
  manual = on;
  $('#za').setAttribute('aria-pressed',!on);
  $('#zm').setAttribute('aria-pressed',on);
  $('#mw').hidden = !on;
  counts();
};
$('#gal').innerHTML = Object.entries(reasons).filter(([code])=>code!=='DUPLICATE_REQUEST')
  .map(([,label])=>`<div><h3>${label}</h3></div>`).join('');
reveal();
busy = true;
counts();
try {
  state = await api(path+'session');
  last = state.last;
  if (last) $('#v4').textContent = $('#hx').textContent = last.ciphertext_hex;
} catch (error) {
  if (error.code !== 'NO_SESSION') reject(error);
} finally {
  busy = false;
  renderKey();
}
