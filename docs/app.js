import {questions,featured} from './questions.js';
import {esc,json,num,pct,interpret,unpack,norm} from './query.js';
const answer=document.querySelector('#answer'),status=document.querySelector('#query-status'),input=document.querySelector('#query'),related=document.querySelector('#related');
const files={chart:'matches',tracking:'tracking-matches',video:'video-matches',pilot:'video-matches'};
let generation=0,filmIndex=0,current,selection,viewMatches=false,matchPage=0,matchText='',nameIndex;
const fmtScope=f=>[f.player, f.opponent&&'against '+f.opponent, f.tour&&({w:'Women',m:'Men'}[f.tour]),f.surface,f.year].filter(Boolean).join(' · ');
function linkFor(f){
  const p=new URLSearchParams();for(const k of ['key','player','opponent','compare','tour','surface','year'])if(f[k])p.set(k,f[k]);return '?'+p;
}
function go(f,push=true){
  if(push)history.pushState(null,'',linkFor(f));
  status.textContent='';return load(f);
}
function goLink(f,label){return '<a class="ask-link" href="'+esc(linkFor(f))+'">'+esc(label)+'</a>';}
function titles(f,extra=[]){
  const keys=[...new Set([...extra,...featured])].filter(k=>k!==f.key).slice(0,5);
  related.innerHTML=keys.map(key=>goLink({...f,key},questions[key][0])).join('');
}
function unsupported(msg,f={}){
  answer.setAttribute('aria-busy','false');answer.innerHTML='<h1>Choose the situation</h1><p>'+esc(msg)+'</p>';
  titles(f);current=null;
}
function court(options,total,mode){
  if(!['lane','landing'].includes(mode))return '';
  const portion=labels=>{const n=options.filter(o=>labels.includes(o.label)).reduce((s,o)=>s+o.n,0);return n?pct(n,total):'—';};
  const labels=['Forehand side',mode==='landing'?'Deep middle':'Middle','Backhand side'];
  const columnX=[97,240,383];const percent=labels.map(label=>portion([label]));
  return '<div><div class="court-box"><svg viewBox="0 0 480 237" role="img" aria-label="Target areas shown from the hitter’s view">'+
    '<rect width="480" height="237" fill="#e7ecef"/><rect x="30" y="29" width="420" height="194" fill="#c2d4df"/><rect x="52" y="29" width="376" height="194" fill="#a3bdcc"/>'+
    (mode==='landing'?'<rect x="165" y="30" width="150" height="45" fill="#7699b2"/>':'<rect x="165" y="30" width="150" height="192" fill="#acc6d5"/>')+
    '<path d="M30 223V29H450V223 M52 223V29 M428 223V29 M52 118H428 M240 118V223 M30 221H450" fill="none" stroke="white" stroke-width="3"/>'+
    '<g fill="#152f41" font-family="Arial,sans-serif" text-anchor="middle">'+labels.map((l,i)=>'<text x="'+columnX[i]+'" y="54" font-size="15">'+l+'</text><text x="'+columnX[i]+'" y="82" font-weight="700" font-size="26">'+percent[i]+'</text>').join('')+'</g>'+
    '<text x="240" y="184" text-anchor="middle" fill="#34536a" font-family="Arial,sans-serif" font-size="15">Receiver’s court</text></svg></div>'+
    '<p class="court-caption">Hitter’s view. Left-handed receivers are reflected so the two wings line up.</p></div>';
}
function matchName(mid,m){
  const who=m?.players?.join(' vs. ')||mid.replaceAll('_',' ');const yr=String(m?.year||m?.date||mid).slice(0,4);
  return who+' · '+String(m?.event||'').replaceAll('_',' ')+' '+yr;
}
function ref(mid,m,source){
  if(source==='chart'||(source==='tracking'&&m?.chart_match))return 'https://www.tennisabstract.com/charting/'+encodeURIComponent(source==='chart'?mid:m.chart_match)+'.html';
  if(source==='tracking')return 'https://github.com/ryurko/hawkeye/blob/981c81204ffe846d1cfdedca1b61eb616511bfd4/ball_trajectory/'+encodeURIComponent(mid)+'_ball_trajectory.csv';
  return m?.unique_video&&m?.source?'https://www.youtube.com/watch?v='+encodeURIComponent(m.source):'https://github.com/F3Set/F3Set/tree/04c6013d0aab13a3f92be58aed958becbcac392d/data/f3set-tennis';
}
function showMatches(){
  const box=document.querySelector('#matches-window');if(!box||!viewMatches)return;
  const {data,cat,source}=current,rows=data.matches.filter(m=>norm(matchName(m.mid,cat[m.mid])).includes(norm(matchText)));
  const per=6,page=rows.slice(matchPage*per,(matchPage+1)*per);
  box.innerHTML='<ul class="match-list">'+page.map(m=>{
    const n=m.options.get(selection.j)||0;
    return '<li><a href="'+esc(ref(m.mid,cat[m.mid],source))+'" target="_blank" rel="noopener">'+esc(matchName(m.mid,cat[m.mid]))+'</a><span>'+esc(selection.label)+' · '+n+' of '+m.n+' ('+pct(n,m.n)+')</span></li>';
  }).join('')+'</ul>'+(rows.length?'<p class="quiet">'+(matchPage*per+1)+'–'+(matchPage*per+page.length)+' of '+num(rows.length)+' matches</p>':'<p>No matching match.</p>')+
  (matchPage?'<button class="plain" id="previous">Previous</button> ':'')+((matchPage+1)*per<rows.length?'<button class="plain" id="next">Next matches</button>':'');
  box.querySelector('#next')?.addEventListener('click',()=>{matchPage++;showMatches();});box.querySelector('#previous')?.addEventListener('click',()=>{matchPage--;showMatches();});
}
function film(f){
  const items=(current.films||[]).filter(x=>x.keys.includes(f.key)&&(!f.player||norm(x.player)===norm(f.player))&&(!f.opponent||norm(x.opponent)===norm(f.opponent))&&(!f.year||String(x.year)===f.year)&&(!f.tour||x.tour===f.tour)&&(!f.surface||x.surface===f.surface));
  const e=items[filmIndex%items.length];if(!e)return '';
  return '<section class="film"><h2>One point on film</h2><p>'+esc(e.label)+'</p><button type="button" id="play-film">Play from '+esc(e.clock)+' ▷</button> <a href="https://www.youtube.com/watch?v='+esc(e.video)+'&amp;t='+e.second+'s" target="_blank" rel="noopener">Open on YouTube</a> '+(items.length>1?'<button class="plain" id="next-film">Next filmed point</button>':'')+'<div id="film-player" data-video="'+esc(e.video)+'" data-second="'+e.second+'"></div></section>';
}
function render(){
  if(!current)return;
  const {f,data,cat,source}=current,[title,description,,mode]=questions[f.key];const scope=fmtScope(f);
  if(!data.total){
    answer.innerHTML='<h1>'+esc(title)+'</h1><p>No matching observations'+(scope?' for '+esc(scope):'')+'.</p>'+goLink({key:f.key},'Show all players and matches');
    return;
  }
  const selected=selection||data.opts[0];selection=selected;
  const opts=data.opts.map(o=>'<button type="button" class="result-row" data-choice="'+o.j+'" aria-pressed="'+(o.j===selection.j)+'"><span class="label">'+esc(o.label)+'</span><span class="pct">'+pct(o.n,data.total)+'</span><span class="bar"><i style="width:'+100*o.n/data.total+'%"></i></span></button>').join('');
  const pic=court(data.opts,data.total,mode);
  const onlyCourtBounds=source==='tracking'&&mode==='landing';
  const comp=current.comp;
  const otherN=comp?.opts.find(option=>option.label===selected.label)?.n||0;
  const comparison=comp?.total?num(otherN)+' of '+num(comp.total)+' ('+pct(otherN,comp.total)+') across '+num(comp.matches.length)+' matches.':'No matching observations.';
  answer.innerHTML='<h1>'+esc(title)+'</h1><p class="scope">'+(scope?esc(scope)+' · ':'')+num(data.total)+' observations · '+num(data.matches.length)+(data.matches.length===1?' match · ':' matches · ')+num(data.players)+(data.players===1?' hitter':' hitters')+'</p>'+
    '<div class="board'+(pic?'':' single')+'">'+pic+'<div class="rows">'+opts+'</div></div>'+
    '<p class="focus-text"><strong>'+esc(selected.label)+'</strong> accounted for '+num(selected.n)+' of '+num(data.total)+' ('+pct(selected.n,data.total)+'). The hitter won '+num(selected.won)+' of those '+num(selected.n)+' points ('+pct(selected.won,selected.n)+').</p>'+
    (comp?'<p class="focus-text"><strong>'+esc(f.compare)+'</strong> · '+comparison+'</p>':'')+
    '<p class="definition">'+esc(description)+'</p><button type="button" class="plain" id="toggle-matches" aria-expanded="'+viewMatches+'">'+(viewMatches?'Hide matches':'See the '+num(data.matches.length)+' matches')+'</button>'+
    (viewMatches?'<div class="inline-form"><label for="match-filter">Find a match</label><input id="match-filter" value="'+esc(matchText)+'" placeholder="Player, event or year"></div><div id="matches-window"></div>':'')+
    film(f)+'<p class="source-line">'+(onlyCourtBounds?'Missing and missed landings remain in the denominator. ':'')+'Point wins describe the situations in which players chose each shot. <a href="./study.html#definitions">How the counts work</a></p>';
  answer.querySelectorAll('[data-choice]').forEach(el=>el.onclick=()=>{selection=data.opts.find(o=>o.j===Number(el.dataset.choice));render();});
  answer.querySelector('#toggle-matches').onclick=()=>{viewMatches=!viewMatches;render();if(viewMatches)document.querySelector('#match-filter')?.focus({preventScroll:true});};
  answer.querySelector('#match-filter')?.addEventListener('input',e=>{matchText=e.target.value;matchPage=0;showMatches();});showMatches();
  answer.querySelector('#next-film')?.addEventListener('click',()=>{filmIndex++;render();});
  answer.querySelector('#play-film')?.addEventListener('click',e=>{const host=document.querySelector('#film-player');host.innerHTML='<iframe title="Match footage" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen src="https://www.youtube-nocookie.com/embed/'+encodeURIComponent(host.dataset.video)+'?autoplay=1&amp;start='+Number(host.dataset.second)+'"></iframe>';e.target.hidden=true;});
}
async function load(f){
  const gen=++generation;
  if(f.key==='forecast'){location.href='./forecast.html';return;}
  if(!questions[f.key]){
    const msg={'clarify-drop':'Did you mean the player hitting the drop shot, or the opponent chasing it? Those are different decisions.','unmeasured-slide':'Sliding requires foot and surface observations. The public lookup currently has ball-contact position and height.','unmeasured-spin':'Shot-specific spin direction and rpm need a rotation measurement. The tracking source reports a magnitude on some final strokes.','body_corridor':'A rally ball can land in the middle while the opponent is several metres away. A body target needs both players’ positions at the same instant.','measured_pace':'Point charts omit elapsed flight time. A speed estimate needs timed footage aligned to measured contacts.'}[f.key];
    unsupported(msg||'That situation has no published observations.',f);if(f.key==='clarify-drop')related.innerHTML=['drop_reply','drop_direction'].map(key=>goLink({...f,key},questions[key][0])).join('');return;
  }
  answer.setAttribute('aria-busy','true');
  if(!current)answer.innerHTML='<h1>'+esc(questions[f.key][0])+'</h1><p>Loading match counts…</p>';
  const source=questions[f.key][2];
  try{
    const [raw,cat,films]=await Promise.all([json('./data/questions/'+f.key+'.json.gz'),json('./data/'+files[source]+'.json'),json('./data/films.json')]);
    if(gen!==generation)return;
    const data=unpack(raw,cat,f),comp=f.compare?unpack(raw,cat,{...f,player:f.compare}):null;
    current={f,source,data,cat,comp,films};selection=null;filmIndex=0;viewMatches=false;matchPage=0;matchText='';render();
    titles(f,f.key==='short_approach'?['short_return_approach','short_come_in']:f.key.includes('drop')?['drop_reply_type','video_drop_reply','measured_drop_reply']:[]);
    document.title=questions[f.key][0]+' · Open Tennis Decisions';
  }catch(e){if(gen===generation)unsupported('The match data could not load. Refresh to try again.');}
  finally{if(gen===generation)answer.setAttribute('aria-busy','false');}
}
function urlState(){const p=new URLSearchParams(location.search);return {key:p.get('key')||'short_approach',...Object.fromEntries([...p].filter(([k])=>['player','opponent','compare','tour','surface','year'].includes(k)))};}
async function lookup(e){
  e.preventDefault();const raw=input.value.trim();if(!raw)return;
  nameIndex??=await json('./data/players.json');const f=interpret(raw,nameIndex);
  if(f.error){status.textContent=f.error;return;}go(f);
}
document.querySelector('#query-form').addEventListener('submit',lookup);
document.addEventListener('click',e=>{const a=e.target.closest('a.ask-link');if(!a||e.metaKey||e.ctrlKey)return;e.preventDefault();history.pushState(null,'',a.href);input.value='';status.textContent='';load(urlState());});
window.addEventListener('popstate',()=>load(urlState()));load(urlState());
