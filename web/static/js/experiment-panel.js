import {$} from './common.js';
import {comparison, exported, history, shareURL} from './experiment-history.js';

export const settings = c => `${c.n} signals · Eve ${c.eve}% · gate ${c.g}% · readout ${c.r}% · sample ${c.v}% · threshold ${c.t}%`+
  (c.seed===null?'':` · seed ${c.seed}`);
const pct = x => x===null?'Unavailable':(100*x).toFixed(2)+'%';

export function setupPanel(readConfig, reopen, restore) {
  let storage;
  try {storage=window.localStorage;}catch { /* The notebook still works for this tab. */ }
  const log=history(storage), selections=new Set();
  let current=null;
  const status=text=>$('#journal-status').textContent=text;
  const element=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
  const button=(text,action)=>{
    const b=element('button',text);b.type='button';b.className='btn s';b.onclick=action;return b;
  };
  function compare(){
    const entries=comparison(log.list(),selections), root=$('#comparison-table');
    root.replaceChildren();
    if(!entries.length)return;
    const table=document.createElement('table');
    table.className='tbl';
    table.createCaption().textContent='Saved experiment comparison';
    const line=(name,values,head=false)=>{
      const row=table.insertRow();
      row.append(Object.assign(element('th',name),{scope:head?'col':'row'}));
      for(const value of values)row.append(Object.assign(element(head?'th':'td',value),head?{scope:'col'}:{}));
    };
    line('Measurement',entries.map(e=>new Date(e.timestamp).toLocaleTimeString()),true);
    line('Original settings',entries.map(e=>settings(e.configuration)));
    for(const [title,field,format] of [
      ['Sample QBER','qber',pct],['Full sifted error · simulator only','full_error_simulator_only',pct],
      ['Sifted bits','sifted'],['Verification bits','disclosed'],['Undisclosed positions','undisclosed'],
      ['Audit decision','decision'],['Runtime','seconds',n=>n.toFixed(3)+' s'],
    ])line(title,entries.map(e=>format?format(e.measured[field]):e.measured[field]));
    root.append(table);
  }
  function draw(){
    const list=$('#journal-list');
    list.replaceChildren();
    if(!log.list().length)list.textContent='Completed runs appear here.';
    log.list().forEach((entry,index)=>{
      const row=element('li',''), meta=element('p',settings(entry.configuration));
      meta.className='h';
      const check=document.createElement('input');
      check.type='checkbox';check.dataset.compare=index;check.checked=selections.has(index);
      const label=element('label',' Compare');label.prepend(check);
      check.onchange=()=>{
        if(check.checked&&selections.size===3){check.checked=false;status('Choose at most three experiments.');return;}
        if(check.checked)selections.add(index);else selections.delete(index);
        status(selections.size+' selected. Choose two or three to compare.');
        compare();
      };
      row.append(element('strong',new Date(entry.timestamp).toLocaleString()+' · '+pct(entry.measured.qber)+' · '+entry.measured.decision),meta,
        button('Reopen result',()=>reopen(entry)),button('Restore settings',()=>restore(entry.configuration)),label);
      list.append(row);
    });
    compare();
  }
  $('#clear-history').onclick=()=>{log.clear();selections.clear();draw();status('Experiment history cleared.');};
  $('#share-config').onclick=async()=>{
    let url;
    try{url=shareURL(location.href,readConfig());}catch(error){status(error.message);return;}
    try{await navigator.clipboard.writeText(url);status('Setup link copied. It opens the controls without running a simulation.');}
    catch{const input=$('#share-fallback');input.hidden=false;input.value=url;input.select();status('Select and copy this setup link.');}
  };
  for(const format of ['csv','json'])$('#export-'+format).onclick=()=>{
    if(!current)return;
    const url=URL.createObjectURL(new Blob([exported(current,format)],{type:format==='csv'?'text/csv':'application/json'}));
    const a=document.createElement('a');a.href=url;a.download='q-sentinel-experiment.'+format;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  draw();
  return {
    save(entry){log.add(entry);selections.clear();draw();},
    current(entry){current=entry;for(const f of ['csv','json'])$('#export-'+f).disabled=!entry;},
    status,
  };
}
