import {json,num,pct,esc} from './query.js';
import {states,cues,contextLabels,filterBook,grouped} from './board-core.js';
const host=document.getElementById('position');
const params=new URLSearchParams(location.search);
const [book,catalog,cases,scoreBook,filmIndex]=await Promise.all([json('./data/position-book.json.gz'),json('./data/matches.json'),json('./data/style-cases.json'),params.has('context')?json('./data/score-context.json.gz'):{},json('./data/film-index.json')]);
const {get:field,rows,state,custom,contexts}=filterBook(book,catalog,params,scoreBook);
const get=(row,key)=>key==='commitment'?(field(row,'approach')?'Approach marked':'No approach marked'):field(row,key);
const first=({stroke:'stroke',direction:'direction',landing:'landing',commitment:'commitment'})[params.get('measure')]||state.first||'landing';
const steps=[first,'next_family','third_family'];
const headings=['What did the hitter do?','How did the opponent reply?','What did the original hitter play next?'];
const picks=[params.get('move'),params.get('reply')].filter(v=>v!==null);
let showExamples=false;
function contactFilm(row){
 const source=filmIndex[get(row,'match')];
 if(!source)return null;
 const seconds=source.contacts[get(row,'point')+'.'+get(row,'shot')];
 if(seconds===undefined)return null;
 return 'https://www.youtube.com/watch?v='+encodeURIComponent(source.video)+'&t='+Math.max(0,Math.floor(seconds)-2)+'s';
}
function distinctExamples(slice){
 const matches=new Set(),found=[];
 for(const row of [...slice.filter(contactFilm),...slice]){
  const mid=get(row,'match');
  if(matches.has(mid))continue;
  matches.add(mid);found.push(row);
  if(found.length===5)break;
 }
 return found;
}
function navigate(){
 ['move','reply'].forEach((key,i)=>{if(picks[i])params.set(key,picks[i]);else params.delete(key);});
 const url=new URL(location.href);url.search=params;history.pushState(null,'',url);showExamples=false;render();
}
function render(){
 let slice=rows;let trace='';
 for(let i=0;i<picks.length;i++){const previous=slice;slice=slice.filter(r=>get(r,steps[i])===picks[i]);trace+='<li>'+esc(picks[i])+' · '+num(slice.length)+' of '+num(previous.length)+' ('+pct(slice.length,previous.length)+')</li>';}
 const depth=picks.length,key=steps[depth],opts=grouped(slice,key,get);const matches=new Set(slice.map(r=>get(r,'match'))).size;
 const players=new Set(slice.map(r=>get(r,'hitter'))).size;
 const eligible=slice.length===0?'No matching observations.':num(slice.length)+' observations · '+matches+(matches===1?' match':' matches')+' · '+players+(players===1?' hitter':' hitters');
 const scope=[...['player','opponent','tour','surface','year','event'].map(k=>params.get(k)&&((k==='opponent'?'against ':'')+({m:'Men',w:'Women'}[params.get(k)]||params.get(k)))),...custom.map(c=>cues[c].label),...contexts.map(c=>contextLabels[c])].filter(Boolean);
 const finished=depth>0&&picks.at(-1)==='No further tracked contact';
 const filmed=cases.find(c=>slice.some(r=>get(r,'match')===c.record.match&&get(r,'point')===Number(c.record.point)&&get(r,'shot')===Number(c.record.shot)));
 const sample=showExamples?distinctExamples(slice):[];
 const located=filmed?null:slice.find(contactFilm);
 const annotation=located?'<p class="source-clip">'+esc(catalog[get(located,'match')].players.join(' vs. '))+', point '+get(located,'point')+', shot '+get(located,'shot')+'. '+esc(get(located,'hitter'))+' · '+esc(get(located,'stroke'))+'. <a target="_blank" rel="noopener" href="'+esc(contactFilm(located))+'">Watch the annotated contact ↗</a></p>':'';
 host.innerHTML='<p><strong>'+esc(state.title)+'</strong>. '+esc(state.explain)+'</p>'+(scope.length?'<p>'+esc(scope.join(' · '))+'</p>':'')+
 (trace?'<ol class="trace">'+trace+'</ol>':'')+'<h2>'+esc(finished?'The tracked sequence ended':headings[depth])+'</h2><p class="scope">'+eligible+'</p>'+
 (!finished?'<div class="rows branch-rows">'+opts.map(o=>{const inside='<span>'+esc(o.label)+'</span><b>'+pct(o.n,slice.length)+'</b><span class="branch-count">'+num(o.n)+' of '+num(slice.length)+(depth<2?' →':'')+'</span><span class="bar"><i style="width:'+100*o.n/slice.length+'%"></i></span>';return depth<2?'<button type="button" class="result-row" data-pick="'+esc(o.label)+'">'+inside+'</button>':'<div class="result-row">'+inside+'</div>';}).join('')+'</div>':'')+
 (slice.length?'<p>The original hitter won '+num(slice.reduce((a,r)=>a+get(r,'won'),0))+' of these '+num(slice.length)+' points ('+pct(slice.reduce((a,r)=>a+get(r,'won'),0),slice.length)+').</p>':'')+
 (filmed?'<p class="source-clip">'+esc(filmed.actual)+' <a target="_blank" rel="noopener" href="'+esc(filmed.url)+'">Watch the point ↗</a></p>':annotation)+
 (depth?'<button class="plain" id="back-move">← Previous move</button> ':'')+(slice.length?'<button class="plain" id="examples">'+(showExamples?'Hide':'See')+' source points</button>':'')+
 (showExamples?'<ul class="match-list">'+sample.map(r=>{const m=get(r,'match');return '<li><a target="_blank" rel="noopener" href="https://www.tennisabstract.com/charting/'+encodeURIComponent(m)+'.html">'+esc(catalog[m]?.players?.join(' vs. ')||m)+'</a><span>Point '+get(r,'point')+', shot '+get(r,'shot')+' · '+esc(get(r,'hitter'))+' · '+esc(get(r,'stroke'))+'</span>'+(contactFilm(r)?'<a target="_blank" rel="noopener" href="'+esc(contactFilm(r))+'">Watch this contact ↗</a>':'')+'</li>';}).join('')+'</ul>':'')+
 '<section><h2>Start from another situation</h2><div id="related">'+Object.entries(states).filter(([k,v])=>k!=="all"&&v!==state).map(([k,v])=>'<a class="ask-link" href="?state='+k+'">'+esc(v.title)+'</a>').join('')+'</div></section>';
 host.querySelectorAll('[data-pick]').forEach(b=>b.onclick=()=>{picks.push(b.dataset.pick);navigate();});
 host.querySelector('#back-move')?.addEventListener('click',()=>{picks.pop();navigate();});
 host.querySelector('#examples')?.addEventListener('click',()=>{showExamples=!showExamples;render();});
}
window.addEventListener('popstate',()=>location.reload());render();
