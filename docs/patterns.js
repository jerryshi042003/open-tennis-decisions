import {mediaViewer,thumbnail,posterPath} from './pattern-media.js';
const view = document.querySelector('#view');
const warn = document.querySelector('#alert');
const prefix = 'open-tennis-pattern-book:v1:';
let catalog, counts, scenes, release = () => {};
const fmt = new Intl.NumberFormat();
const norm = value => value.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
const e = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const day = () => {const d=new Date(); return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');};
const href = p => '#' + encodeURIComponent(p.id);
function stored(type) {
  const values=[];
  for(let i=0;i<localStorage.length;i++){
    const key=localStorage.key(i);
    if(key?.startsWith(prefix+type+':')) values.push(JSON.parse(localStorage.getItem(key)));
  }
  return values;
}
function save(type, value) {
  try { localStorage.setItem(prefix+type+':'+value.id, JSON.stringify(value)); return true; }
  catch { warn.textContent='Your browser could not save this entry. Keep this page open and check browser storage.'; return false; }
}
function all(){return [...catalog.patterns,...stored('custom')];}
function rows(p){return stored('log').filter(r=>!p || r.pattern===p.id).sort((a,b)=>b.date.localeCompare(a.date)||b.saved.localeCompare(a.saved));}
function list(ps){return '<ul class="pattern-list">'+ps.map(p=>'<li><a href="'+href(p)+'">'+e(p.name)+'</a></li>').join('')+'</ul>';}
function back(label='All patterns',target='#'){return '<a class="back" href="'+target+'">← '+label+'</a>';}
function library(){
  const ps=all();
  view.innerHTML='<h1>Shot patterns</h1><label class="search-label"><input type="search" id="search" aria-label="Find a pattern" placeholder="Search patterns"></label><div id="results"></div>';
  const search=view.querySelector('#search');
  function filter(){
    const terms=norm(search.value).split(' ').filter(Boolean);
    const result=ps.filter(p=>terms.every(t=>norm([p.name,p.group,p.cue,p.sequence].join(' ')).includes(t)));
    const groups=[...new Set(result.map(p=>p.group))];
    const rows=items=>items.map(p=>'<li><a class="scene-row" href="'+href(p)+'">'+(p.film?.length?'<img class="row-still" alt="" loading="lazy" src="'+e(posterPath(p.film[0]))+'">':scenes[p.id]?'<canvas aria-hidden="true" data-preview="'+e(p.id)+'"></canvas>':'')+'<span>'+e(p.name)+'</span><i aria-hidden="true">›</i></a></li>').join('');
    view.querySelector('#results').innerHTML=result.length?groups.map(g=>'<section><h2>'+e(g)+'</h2><ul class="pattern-list">'+rows(result.filter(p=>p.group===g))+'</ul></section>').join(''):'<p>No matching pattern.</p><a href="#new">Add your own pattern</a>';
    view.querySelectorAll('[data-preview]').forEach(c=>thumbnail(c,scenes[c.dataset.preview]));
  }
  search.oninput=filter;filter();
}
function tracked(p) {
  const r=counts[p.id];
  if(!r) return '';
  const n={'one-cross':1,'two-cross':2,'three-cross':3}[p.id];
  const line=r.directions['Down the line']||0;
  const options=Object.entries(r.directions).sort((a,b)=>b[1]-a[1]).map(([name,k])=>'<li>'+e(name)+' · '+k+' ('+(100*k/r.total).toFixed(1)+'%)</li>').join('');
  const ex=r.examples[0];
  return '<section><h2>What the pros did</h2><p>After '+n+' crosscourt '+(n===1?'exchange':'exchanges')+', the hitter went down the line <strong>'+line+' of '+fmt.format(r.total)+' times ('+(100*line/r.total).toFixed(1)+'%)</strong>. That finish appeared in '+r.lineMatches+' matches.</p><details><summary>Other choices and how we counted</summary><ul>'+options+'</ul><p>Both players had to trade '+n+' crosscourt '+(n===1?'groundstroke each':'groundstrokes each')+' in a row and the first hitter had to play another tracked groundstroke. Misses count. Windows can overlap. This measures the sequence in '+r.matches+' eligible matches.</p><p>'+e(ex.hitter)+' · chart point '+ex.point+', shots '+ex.start+'–'+ex.end+'</p></details></section>';
}
function history(p){
  const logs=rows(p); if(!logs.length)return '<p>No entries yet.</p>';
  return logs.map(r=>'<article class="journal"><strong>'+e(r.date)+' · '+e(r.context)+'</strong><p>'+e(r.session)+(r.note?' · '+e(r.note):'')+'</p><p>'+e(r.attempts)+' '+(r.context==='Practice'?'reps':'uses')+(r.won===null?'':' · '+r.won+' points won')+(r.confidence===null?'':' · confidence '+r.confidence+'/10')+'</p><button type="button" class="plain" data-edit="'+e(r.id)+'">Edit entry</button></article>').join('');
}
function detail(p){
  const logs=rows(p), matches=logs.filter(r=>r.context==='Match'), practice=logs.filter(r=>r.context==='Practice');
  const total=rs=>rs.reduce((s,r)=>s+r.attempts,0);
  const rated=logs.find(r=>r.confidence!==null);
  const scored=matches.filter(r=>r.won!==null);
  const won=scored.reduce((s,r)=>s+r.won,0);
  view.innerHTML=back('Shot patterns')+'<h1 class="pattern-title">'+e(p.name)+'</h1><section id="viewer" aria-label="Pattern demonstration"></section><p class="sequence">'+e(p.sequence)+'</p><button type="button" id="log" class="primary">Log this pattern</button>'+
    (logs.length?'<h2>Your history</h2><p>'+total(matches)+' match uses · '+total(practice)+' practice reps'+(rated?' · last confidence '+rated.confidence+'/10':'')+(scored.length?' · '+won+'/'+total(scored)+' known match points won':'')+'</p>'+history(p):'')+tracked(p);
  release=mediaViewer(view.querySelector('#viewer'),p,scenes[p.id]);
  document.querySelector('#log').onclick=()=>logForm(p);
  for(const b of view.querySelectorAll('[data-edit]')) b.onclick=()=>logForm(p,logs.find(r=>r.id===b.dataset.edit));
}
function book(){
  const logs=rows(), custom=stored('custom'),ids=new Set([...logs.map(r=>r.pattern),...custom.map(p=>p.id)]);
  const ps=all().filter(p=>ids.has(p.id));
  const bySession=new Map();
  for(const log of logs.filter(r=>r.context==='Match')){
    const key=log.date+' · '+log.session;
    if(!bySession.has(key))bySession.set(key,new Map());
    const totals=bySession.get(key);
    totals.set(log.pattern,(totals.get(log.pattern)||0)+log.attempts);
  }
  const sessions=[...bySession].map(([title,totals])=>'<article class="journal"><strong>'+e(title)+'</strong><p>'+[...totals].map(([id,n])=>{
    const p=ps.find(p=>p.id===id);return p?'<a href="'+href(p)+'">'+e(p.name)+'</a> × '+n:'';
  }).join('<br>')+'</p></article>').join('');
  const personalList='<ul class="pattern-list">'+ps.map(p=>{
    const relevant=logs.filter(r=>r.pattern===p.id);
    const rating=relevant.find(r=>r.confidence!==null);
    return '<li><a href="'+href(p)+'">'+e(p.name)+(rating?' · '+rating.confidence+'/10':'')+'</a></li>';
  }).join('')+'</ul>';
  view.innerHTML=back()+'<h1>My patterns</h1><p>Patterns you create or log stay in this browser on this device.</p><div class="inline-actions"><a href="#">Log from the library</a><a href="#new">Add a new pattern</a></div>'+(ps.length?personalList:'<p>Your first logged pattern will appear here.</p>')+(sessions?'<h2>By match</h2>'+sessions:'')+(logs.length||custom.length?'<button class="plain" id="export">Download my pattern history</button>':'');
  const button=document.querySelector('#export');
  if(button)button.onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify({version:1,custom,logs},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='my-tennis-patterns.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
}
function newPattern(){
  view.innerHTML=back('My patterns','#my-book')+'<h1>Add a pattern</h1><form><label>Name<input name="name" maxlength="100" required></label><label>When would you use it?<textarea name="cue" maxlength="800" required></textarea></label><label>Shot sequence<textarea name="seq" maxlength="1200" required placeholder="What did you hit? What came back? What did you hit next?"></textarea></label><button class="primary">Save pattern</button></form>';
  view.querySelector('form').onsubmit=ev=>{
    ev.preventDefault(); const f=new FormData(ev.target),value=k=>String(f.get(k)).trim();
    if(!value('name')||!value('cue')||!value('seq')){warn.textContent='Fill in the name, situation and sequence.';return;}
    const existing=all().find(p=>norm(p.name)===norm(value('name')));
    if(existing){warn.textContent='That name is already in your library. Choose it to log another use.';return;}
    const p={id:'custom-'+crypto.randomUUID(),name:value('name'),cue:value('cue'),sequence:value('seq'),check:'',group:'My additions'};
    if(save('custom',p))location.hash=href(p);
  };
}
function logForm(p,r){
  release();release=()=>{};
  const option=(v,selected)=>'<option'+(String(selected)===String(v)?' selected':'')+'>'+e(v)+'</option>';
  view.innerHTML=back('Pattern',href(p))+'<h1>'+e(r?'Edit entry':'Log this pattern')+'</h1><p>'+e(p.name)+'</p><form><label>Session type<select name="context">'+['Match','Practice'].map(v=>option(v,r?.context)).join('')+'</select></label><label>Date<input name="date" type="date" required value="'+e(r?.date??day())+'"></label><label>Match or practice name<input list="session-names" name="session" required maxlength="120" value="'+e(r?.session)+'" placeholder="Opponent or session"></label><datalist id="session-names">'+[...new Set(rows().map(log=>log.session))].map(name=>'<option value="'+e(name)+'"></option>').join('')+'</datalist><label>Times used<input name="attempts" type="number" min="1" max="9999" required value="'+(r?.attempts??1)+'"></label><label id="won-label">Points won, if counted<input name="won" type="number" min="0" value="'+e(r?.won)+'"></label><label>Confidence in this pattern<select name="confidence"><option value="">Unrated</option>'+Array.from({length:10},(_,i)=>option(i+1,r?.confidence)).join('')+'</select></label><label>When did you use it?<textarea name="note" maxlength="1200" placeholder="Score, incoming ball, opponent position or reply">'+e(r?.note)+'</textarea></label><button class="primary">Save entry</button></form>';
  const f=view.querySelector('form');
  const sync=()=>{f.won.disabled=f.context.value==='Practice';document.querySelector('#won-label').hidden=f.won.disabled;f.won.max=f.attempts.value;};
  sync(); f.context.onchange=sync;f.attempts.oninput=sync;
  f.onsubmit=ev=>{
    ev.preventDefault(); if(!f.session.value.trim()){warn.textContent='Give the session a name.';return;}
    const value={id:r?.id??crypto.randomUUID(),pattern:p.id,date:f.date.value,context:f.context.value,session:f.session.value.trim(),attempts:Number(f.attempts.value),won:f.won.disabled||f.won.value===''?null:Number(f.won.value),confidence:f.confidence.value===''?null:Number(f.confidence.value),note:f.note.value.trim(),saved:new Date().toISOString()};
    if(save('log',value)) {warn.textContent='';detail(p);window.scrollTo(0,0);}
  };
  view.querySelector('.back').onclick=ev=>{ev.preventDefault();detail(p);window.scrollTo(0,0);};
  window.scrollTo(0,0);
}
function render(){
  release();release=()=>{};
  warn.textContent='';
  const id=location.hash.slice(1);
  if(id==='my-book')book();else if(id==='new')newPattern();
  else {const p=all().find(p=>p.id===id);if(p)detail(p);else library();}
  window.scrollTo(0,0);
}
try{
  [catalog,counts,{scenes}]=await Promise.all(['patterns','pattern-counts','pattern-scenes'].map(async f=>{
    const response=await fetch('./data/'+f+'.json');if(!response.ok)throw Error('Could not load '+f);return response.json();
  }));
  window.addEventListener('hashchange',render);
  render();
}catch(error){warn.textContent='Could not open the library or your saved entries. Reload this page in a browser with storage available.';}
