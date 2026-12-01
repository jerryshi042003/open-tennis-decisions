import {json,esc,pct} from './query.js';
import {predict} from './forecast-core.js';
const body=document.querySelector('#model-body');
const [models,cases]=await Promise.all([json('./data/forecast-models.json'),json('./data/forecast-cases.json')]);
let ix=0,state=[...cases[0].features],reveal=false;
const label=['Receiver’s left','Middle','Receiver’s right'];
function render(){
  const c=cases[ix],changed=state.some((v,i)=>v!==c.features[i]);
  const probs=predict(models.landing,state),win=predict(models.point_win,state)[1];
  document.querySelector('#case-name').textContent=c.title;
  // From the hitter's view, +lateral runs to the left, toward the receiver's right.
  const xx=y=>240-y*22,yy=depth=>160+depth*8.8;
  const hx=xx(state[1]),hy=yy(state[0]),px=xx(state[4]),py=yy(-state[3]),bx=xx(state[6]),by=yy(state[5]);
  body.innerHTML='<svg class="model-court" id="space" viewBox="0 0 480 326" tabindex="0" role="application" aria-label="Move the hitter contact with arrow keys or a tap on the lower half">'+
    '<rect width="480" height="326" fill="#e7ecef"/><rect x="119" y="55.4" width="242" height="209.2" fill="#abc2d0"/>'+
    '<path d="M119 55.4H361V264.6H119Z M149.5 55.4V264.6 M330.5 55.4V264.6 M149.5 103.7H330.5 M149.5 216.3H330.5 M240 103.7V216.3" fill="none" stroke="white" stroke-width="2"/><path d="M113 160H367" stroke="#4b6476" stroke-width="2"/>'+
    '<path d="M'+px+' '+py+' L'+bx+' '+by+' L'+hx+' '+hy+'" stroke="#546979" stroke-dasharray="5 4" fill="none" stroke-width="2"/>'+
    '<circle cx="'+px+'" cy="'+py+'" r="4.5" fill="#53606b"/><circle cx="'+bx+'" cy="'+by+'" r="5" fill="white" stroke="#203c50" stroke-width="2"/>'+
    '<circle cx="'+hx+'" cy="'+hy+'" r="7" fill="#143e67" stroke="white" stroke-width="2"/>'+
    '<g font-family="Arial,sans-serif" fill="#1e3346" text-anchor="middle" font-size="15"><text x="240" y="26">Opponent’s previous contact</text><text x="240" y="316">Hitter’s contact</text></g></svg>'+
    '<p class="court-caption">Tap the lower half to move contact, or use the arrow keys. The open circle is the incoming bounce. Other inputs stay fixed.</p>'+
    '<div class="rows">'+label.map((l,i)=>'<div class="result-row"><span>'+l+'</span><b>'+pct(probs[i],1)+'</b><span class="bar"><i style="width:'+100*probs[i]+'%"></i></span></div>').join('')+'</div>'+
    '<p class="model-result">Chance the hitter wins the point <strong>'+pct(win,1)+'</strong>.</p>'+
    (changed?'<button class="plain" id="reset">Restore the measured contact</button>':reveal?'<p><strong>What happened</strong> · '+esc(c.actual)+'</p>':'<button class="primary" id="reveal">Reveal the shot</button>')+
    ' <button class="plain" id="another">Another point</button>';
  const svg=document.querySelector('#space');
  const move=(depth,side,keyboard=false)=>{state[0]=Math.max(.4,Math.min(16.8,depth));state[1]=Math.max(-8,Math.min(8,side));reveal=false;render();if(keyboard)document.querySelector('#space').focus();};
  svg.onclick=e=>{const point=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());if(point.y>160)move((point.y-160)/8.8,(240-point.x)/22);};
  svg.onkeydown=e=>{const delta={ArrowLeft:[0,.3],ArrowRight:[0,-.3],ArrowUp:[-.3,0],ArrowDown:[.3,0]}[e.key];if(delta){e.preventDefault();move(state[0]+delta[0],state[1]+delta[1],true);}};
  document.querySelector('#reveal')?.addEventListener('click',()=>{reveal=true;render();});
  document.querySelector('#reset')?.addEventListener('click',()=>{state=[...c.features];reveal=false;render();});
  document.querySelector('#another').onclick=()=>{ix=(ix+1)%cases.length;state=[...cases[ix].features];reveal=false;render();};
}render();
