import {json,esc,pct} from './query.js';
import {predict} from './forecast-core.js';
import {evaluateMap,drawMap} from './spatial-core.js';
const body=document.querySelector('#model-body');
const [models,cases,map,audit]=await Promise.all([json('./data/forecast-models.json'),json('./data/forecast-cases.json'),json('./data/spatial-map-model.json'),json('./data/forecast-audit.json')]);
let ix=0,state=[...cases[0].features],reveal=false,fine=new URLSearchParams(location.search).get('view')==='zones';
const labels=['Receiver’s left','Middle','Receiver’s right'];
// Side-on plan view with equal metre scales. Near/hitter-left becomes screen-left.
const scale=12,origin=[220,119];
const pt=(depth,side)=>[origin[0]+depth*scale,origin[1]-side*scale];
const xy=p=>p.join(' ');
function line(d1,s1,d2,s2){return 'M'+xy(pt(d1,s1))+'L'+xy(pt(d2,s2));}
function observedReliability(probs){
 const bucket=Math.floor(Math.max(...probs)*10);
 const check=audit.landing.confidence_bins.find(row=>Math.floor(row.confidence*10)===bucket);
 if(!check)return '';
 const successes=Math.round(check.correct*check.n);
 return '<p id="reliability">When the model gave its first choice '+(bucket*10)+'–'+((bucket+1)*10)+'% probability, that band was right on '+successes.toLocaleString('en-US')+' of '+check.n.toLocaleString('en-US')+' held-out shots ('+pct(successes,check.n)+').</p>';
}
function render(){
 const c=cases[ix],changed=state.some((v,i)=>v!==c.features[i]);
 const probs=predict(models.landing,state),win=predict(models.point_win,state)[1];
 document.querySelector('#case-name').textContent=c.title;
 const hit=pt(-state[0],state[1]),opp=pt(state[3],state[4]),bounce=pt(-state[5],state[6]);
 const border=pt(-11.885,5.485);
 const paint=[line(-11.885,-4.115,11.885,-4.115),line(-11.885,4.115,11.885,4.115),line(-6.4,-4.115,-6.4,4.115),line(6.4,-4.115,6.4,4.115),line(-6.4,0,6.4,0)].join(' ');
 const leaf=evaluateMap(map,state);
 const ball=(p,r,color)=>'<circle cx="'+p[0]+'" cy="'+p[1]+'" r="'+r+'" stroke="#233f53" stroke-width="1.5" fill="'+color+'"/>';
 body.innerHTML='<svg class="model-court" id="space" viewBox="0 0 440 236" tabindex="0" role="application" aria-label="Move the hitter contact with arrow keys or tap on the left half">'+
 '<rect width="440" height="236" fill="#e7ecef"/><rect x="'+border[0]+'" y="'+border[1]+'" width="'+23.77*scale+'" height="'+10.97*scale+'" fill="#abc2d0" stroke="white" stroke-width="2"/>'+
 '<path d="'+paint+'" stroke="white" stroke-width="2" fill="none"/><path d="'+line(0,-5.8,0,5.8)+'" stroke="#506a7d" stroke-width="2"/>'+
 '<path d="M'+xy(opp)+' L'+xy(bounce)+' L'+xy(hit)+'" stroke="#496173" stroke-dasharray="4 3" fill="none" stroke-width="2"/>'+
 ball(opp,4,'#6e7d86')+ball(bounce,5,'white')+ball(hit,6,'#164773')+
 '<g font-family="Arial,sans-serif" fill="#1e3346" text-anchor="middle" font-size="16"><text x="110" y="25">Hitter</text><text x="325" y="25">Opponent</text></g></svg>'+
 '<p class="court-caption">Tap the left half to move the hitter’s contact, or use the arrow keys. The open circle is the incoming bounce. The gray dot is the opponent’s previous contact.</p>'+
 '<div class="answer-controls"><button class="plain" id="coarse" aria-pressed="'+!fine+'">Three directions</button><button class="plain" id="fine" aria-pressed="'+fine+'">Nine landing zones</button></div>'+
 (fine?drawMap(map,leaf)+'<p>The dot is the typical landing among '+leaf.n.toLocaleString('en-US')+' similar training shots. The dashed circle has a 4.05 m radius. Across all test situations it covered 79.6% of actual bounces. The receiver’s right is at the top.</p>':'<div class="rows">'+labels.map((l,i)=>'<div class="result-row"><span>'+l+'</span><b>'+pct(probs[i],1)+'</b><span class="bar"><i style="width:'+100*probs[i]+'%"></i></span></div>').join('')+'</div>')+
 (fine?'':observedReliability(probs))+
 '<p class="model-result">Chance the hitter wins the point <strong>'+pct(win,1)+'</strong>.</p>'+
 (changed?'<button class="plain" id="reset">Restore the measured contact</button>':reveal?'<p><strong>What happened</strong> · '+esc(c.actual)+'</p>':'<button class="primary" id="reveal">Reveal the shot</button>')+
 ' <button class="plain" id="another">Another point</button>';
 for(const [key,value] of [['coarse',false],['fine',true]])document.querySelector('#'+key).onclick=()=>{fine=value;const u=new URL(location.href);if(fine)u.searchParams.set('view','zones');else u.searchParams.delete('view');history.replaceState(null,'',u);render();};
 const svg=document.querySelector('#space');
 const move=(depth,side,keyboard=false)=>{state[0]=Math.max(.4,Math.min(16.8,depth));state[1]=Math.max(-8,Math.min(8,side));reveal=false;render();if(keyboard)document.querySelector('#space').focus();};
 svg.onclick=e=>{const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());if(p.x<origin[0])move((origin[0]-p.x)/scale,(origin[1]-p.y)/scale);};
 svg.onkeydown=e=>{const delta={ArrowLeft:[.3,0],ArrowRight:[-.3,0],ArrowUp:[0,.3],ArrowDown:[0,-.3]}[e.key];if(delta){e.preventDefault();move(state[0]+delta[0],state[1]+delta[1],true);}};
 document.querySelector('#reveal')?.addEventListener('click',()=>{reveal=true;render();});
 document.querySelector('#reset')?.addEventListener('click',()=>{state=[...c.features];reveal=false;render();});
 document.querySelector('#another').onclick=()=>{ix=(ix+1)%cases.length;state=[...cases[ix].features];reveal=false;render();};
}
render();
