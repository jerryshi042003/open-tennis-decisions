import {json,esc,pct,num,norm} from './query.js';
import {encodeState,estimateStyles} from './style-core.js';
const [model,cases,audit]=await Promise.all([json('./data/style-neighbors.json.gz'),json('./data/style-cases.json'),json('./data/style-audit.json')]);
const host=document.getElementById('styles');let state=new URLSearchParams(location.search);
function render(){
 const ix=Math.max(0,Math.min(cases.length-1,Math.trunc(Number(state.get('case')))||0)),current=cases[ix],task=state.get('mode')==='landing'?1:0;
 const names=[state.get('a')||'Roger Federer',state.get('b')||'Rafael Nadal'],s=encodeState(model,current.record),forecasts=names.map(name=>estimateStyles(model,s,name)[task]);
 const labels=model.labels[task],rows=labels.map((name,i)=>[name,forecasts[0].probs[i],forecasts[1].probs[i]]).sort((a,b)=>(b[1]+b[2])-(a[1]+a[2]));
 const scores=audit[task?'landing':'action'].scores,field=audit[task?'landing':'action'];
 host.innerHTML='<p><strong>'+esc(current.title)+'</strong></p><p>'+esc(current.context)+'</p><p>Both players receive this same ball. The model compares contact locations, height, incoming flight, previous stroke and hitting wing.</p>'+
 '<form id="select-players"><label for="pair">Compare players</label><div class="search"><input id="pair" value="'+esc(names.join(' vs. '))+'" autocomplete="off"><button>Compare</button></div><p id="name-error" role="status"></p></form>'+
 '<div class="answer-controls"><a href="#" id="action" '+(!task?'aria-current="true"':'')+'>Stroke choice</a><a href="#" id="landing" '+(task?'aria-current="true"':'')+'>Landing or miss</a></div>'+
 '<div class="compare-grid head"><span>Estimated share</span>'+names.map(n=>'<span>'+esc(n.split(' ').at(-1))+'</span>').join('')+'</div>'+
 rows.map(r=>'<div class="compare-grid"><span>'+esc(r[0])+'</span><b>'+pct(r[1],1)+'</b><b>'+pct(r[2],1)+'</b></div>').join('')+
 '<p>'+names.map((n,i)=>esc(n)+' contributed '+num(forecasts[i].own)+' training shots.').join(' ')+' The estimate blends up to '+model.params[task][1]+' of each player’s closest shots with up to '+model.params[task][0]+' from the field.</p>'+
 (state.get('reveal')?'<p><strong>What happened</strong> · '+esc(current.actual)+'</p><p><a href="'+esc(current.url)+'" target="_blank" rel="noopener">Watch or inspect the original point ↗</a></p>':'<button class="primary" id="reveal">Reveal the actual shot</button>')+
 ' <button class="plain" id="another">Another ball</button><section><h2>How good are these estimates?</h2><p>On '+num(scores.position_and_player.n)+' shots from '+field.test_matches+' held-out matches, the player-and-position model picked the most likely '+(task?'landing or miss':'stroke choice')+' correctly '+pct(scores.position_and_player.accuracy,1)+' of the time. The position-only model got '+pct(scores.position_only.accuracy,1)+', and using only the player’s usual choices got '+pct(scores.player_only.accuracy,1)+'.</p><a href="./data/style-audit.json">Class frequencies and probability scores</a></section>';
 function update(changes){for(const [k,v] of Object.entries(changes))v===null?state.delete(k):state.set(k,v);history.pushState(null,'','?'+state);render();}
 for(const [id,n] of [['action','action'],['landing','landing']])host.querySelector('#'+id).onclick=e=>{e.preventDefault();update({mode:n});};
 host.querySelector('#another').onclick=()=>update({case:(ix+1)%cases.length,reveal:null});
 host.querySelector('#reveal')?.addEventListener('click',()=>update({reveal:1}));
 host.querySelector('#select-players').onsubmit=e=>{e.preventDefault();const ns=host.querySelector('#pair').value.split(/\s+(?:vs\.?|versus|and)\s+/i);
   const pick=raw=>{const k=norm(raw);const a=model.players.filter(n=>norm(n)===k||norm(n).split(' ').at(-1)===k);return a.length===1?a[0]:null;};const found=ns.map(pick);
   if(found.length!==2||found.some(n=>!n)){host.querySelector('#name-error').textContent='Enter two players from the linked matches, for example Roger Federer vs. Rafael Nadal.';return;}update({a:found[0],b:found[1]});};
}
window.addEventListener('popstate',()=>{state=new URLSearchParams(location.search);render();});render();
