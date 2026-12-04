const view = document.querySelector('#view');
const warn = document.querySelector('#alert');
const prefix = 'open-tennis-pattern-book:v1:';
let catalog, counts;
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
function library() {
  const ps=all();
  view.innerHTML='<h1>Shot patterns</h1><p class="scope">'+catalog.patterns.length+' practice and match patterns. Start with a situation or a shot sequence.</p><div class="controls"><label>Find a pattern<input type="search" id="search" placeholder="2/1, serve and volley, deep middle…"></label><label>Situation<select id="group"><option value="">All situations</option>'+[...new Set(ps.map(p=>p.group))].map(g=>'<option>'+e(g)+'</option>').join('')+'</select></label></div><div id="results"></div>';
  const search=document.querySelector('#search'), group=document.querySelector('#group');
  function filter(){
    const terms=norm(search.value).split(' ').filter(Boolean);
    const result=ps.filter(p=>(!group.value||group.value===p.group)&&terms.every(t=>norm([p.name,p.group,p.cue,p.sequence].join(' ')).includes(t)));
    document.querySelector('#results').innerHTML=result.length?[...new Set(result.map(p=>p.group))].map(g=>'<section><h2>'+e(g)+'</h2>'+list(result.filter(p=>p.group===g))+'</section>').join(''):'<p>No matching pattern.</p><a href="#new">Add your own pattern</a>';
  }
  search.oninput=filter;group.onchange=filter;filter();
}
function tracked(p) {
  const r=counts[p.id];
  if(!r) return '';
  const n={'one-cross':1,'two-cross':2,'three-cross':3}[p.id];
  const line=r.directions['Down the line']||0;
  const options=Object.entries(r.directions).sort((a,b)=>b[1]-a[1]).map(([name,k])=>'<li>'+e(name)+' · '+k+' ('+(100*k/r.total).toFixed(1)+'%)</li>').join('');
  const ex=r.examples[0];
  const chart='https://www.tennisabstract.com/charting/'+encodeURIComponent(ex.match)+'.html';
  return '<section><h2>What the pros did</h2><p>After '+n+' crosscourt '+(n===1?'exchange':'exchanges')+', the hitter went down the line <strong>'+line+' of '+fmt.format(r.total)+' times ('+(100*line/r.total).toFixed(1)+'%)</strong>. That finish appeared in '+r.lineMatches+' matches.</p><details><summary>Other choices and how we counted</summary><ul>'+options+'</ul><p>Both players had to trade '+n+' crosscourt '+(n===1?'groundstroke each':'groundstrokes each')+' in a row and the first hitter had to play another tracked groundstroke. Misses count. Windows can overlap. This measures the sequence in '+r.matches+' eligible matches, regardless of what the player planned.</p><a href="'+chart+'">'+e(ex.hitter)+' · chart point '+ex.point+', shots '+ex.start+'–'+ex.end+'</a></details></section>';
}
function film(p){
  if(!p.film?.length) return '';
  return '<section><h2>Watch the sequence</h2>'+p.film.map(f=>'<div class="film"><a href="'+e(f.url)+'">'+e(f.label)+'</a><p>'+e(f.note)+'</p></div>').join('')+'</section>';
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
  const source=catalog.sources[p.source];
  view.innerHTML=back()+'<h1>'+e(p.name)+'</h1><p>'+e(p.cue)+'</p><p class="plan">'+e(p.sequence)+'</p><p>'+e(p.check)+'</p><button type="button" id="log" class="primary">Log this pattern</button>'+tracked(p)+film(p)+'<h2>Your history</h2>'+(logs.length?'<p>'+total(matches)+' match uses · '+total(practice)+' practice reps'+(rated?' · last confidence '+rated.confidence+'/10':'')+(scored.length?' · '+won+'/'+total(scored)+' known match points won':'')+'</p>':'')+history(p)+(source?'<p><a href="'+e(source[1])+'">'+(p.adapted?'Related coaching principle':'Source')+' · '+e(source[0])+'</a></p>':(p.editorial?'<p>Practice variation written for this library.</p>':''));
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
  warn.textContent='';
  const id=location.hash.slice(1);
  if(id==='my-book')book();else if(id==='new')newPattern();
  else {const p=all().find(p=>p.id===id);if(p)detail(p);else library();}
  window.scrollTo(0,0);
}
try{
  [catalog,counts]=await Promise.all(['patterns','pattern-counts'].map(async f=>{
    const response=await fetch('./data/'+f+'.json');if(!response.ok)throw Error('Could not load '+f);return response.json();
  }));
  window.addEventListener('hashchange',render);
  render();
}catch(error){warn.textContent='Could not open the library or your saved entries. Reload this page in a browser with storage available.';}
