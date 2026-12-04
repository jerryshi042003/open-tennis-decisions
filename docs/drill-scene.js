// Open's behind-baseline DrillScene camera uses a 10.97 × 23.77 m court.
// These are authored practice routes, not tracking data for the accompanying point.
const actors = {near:'#5ca8ff', far:'#ff7a52', nearPartner:'#88c7ff', farPartner:'#ffad51'};
const airborne = new Set(['volley','swingVolley','overhead']);
const mix = (a,b,t) => a+(b-a)*t;
const lerp = (a,b,t) => a.map((v,i)=>mix(v,b[i],t));
const clamp = x => Math.min(1,Math.max(0,x));
const ease = x => x*x*(3-2*x);
const near = id => id==='near'||id==='nearPartner';
const height = k => ({serve:2.6,swingVolley:1.65,overhead:2.55,halfVolley:.16,onRise:.52,drop:.68}[k]??1.02);

export function practiceScene(scene) {
  let duration=0;
  const steps=scene.steps.map((step,i)=>{
    const next=scene.steps[i+1];
    const intercepted=next && airborne.has(next.kind);
    const length=Math.hypot((step.to[0]-step.from[0])*10.97,(step.to[1]-step.from[1])*23.77);
    const seconds=({lob:2.35,loop:1.95,serve:1.07}[step.kind]??Math.max(1.02,length/14.0));
    const begin=duration;
    duration+=seconds;
    return {...step,begin,seconds,intercepted,end:next?.from??step.to,endHeight:next?height(next.kind):0};
  });
  const tracks={};
  for(const actor of new Set([...steps.map(s=>s.actor),...Object.keys(scene.start||{}),'near','far'])) {
    const first=steps.find(s=>s.actor===actor);
    const initial=scene.start?.[actor]??first?.from??[.5,near(actor)?1:0];
    const points=new Map([[0,initial]]);
    for (const [i,s] of steps.entries()) {
      if(s.actor===actor)points.set(s.begin,s.from);
      if(s.moves?.[actor])points.set(s.begin+s.seconds,s.moves[actor]);
      // On a longer rally recover a step towards center, then move out for the reply.
      if(s.actor===actor && !s.moves?.[actor] && i+2<steps.length && Math.abs(s.from[0]-.5)>.13)
        points.set(s.begin+s.seconds*.82,lerp(s.from,[.5,s.from[1]],.32));
    }
    tracks[actor]=[...points].sort((a,b)=>a[0]-b[0]);
  }
  return {steps,tracks,duration};
}
function position(keys,time) {
  const i=keys.findIndex(k=>k[0]>=time);
  if(i<0)return keys.at(-1)[1];
  if(i===0)return keys[0][1];
  const [a,b]=[keys[i-1],keys[i]];
  return lerp(a[1],b[1],ease(clamp((time-a[0])/(b[0]-a[0]))));
}
function bounceTime(s){return s.endHeight===0?1:s.endHeight<.3?.94:.78}
export function ballAt(s,t) {
  const z=height(s.kind);
  const preferredLift=({lob:4.8,loop:2.5,slice:.75,drop:.48,serve:.30,volley:.60,overhead:.35}[s.kind]??1.15);
  const firstEnd=s.intercepted?s.end:s.to;
  const netU=(.5-s.from[1])/(firstEnd[1]-s.from[1]);
  const topAtEnd=s.intercepted?s.endHeight:0;
  // Choose an arc that clears the tape before the intended short landing.
  const netHeight=.914+.156*Math.min(1,Math.abs(mix(s.from[0],firstEnd[0],netU)-.5)*2);
  const clearance=s.kind==='serve'?.09:.16;
  const minimum=(netHeight+clearance-mix(z,topAtEnd,netU))/(4*netU*(1-netU));
  const lift=Math.max(preferredLift,minimum);
  if(s.intercepted || s.endHeight===0) {
    return [...lerp(s.from,s.end,t),mix(z,s.endHeight,t)+4*lift*t*(1-t)];
  }
  const bounce=bounceTime(s);
  if(t<=bounce) {
    const u=t/bounce;
    return [...lerp(s.from,s.to,u),z*(1-u)+4*lift*u*(1-u)];
  }
  const u=(t-bounce)/(1-bounce);
  return [...lerp(s.to,s.end,u),s.endHeight*u+.34*Math.sin(Math.PI*u)];
}
function camera(w,h,high){
  const eyeY=high?-7:-9,eyeZ=high?22:5.5;
  const dy=(high?10:9)-eyeY,dz=(high?0:.5)-eyeZ,len=Math.hypot(dy,dz);
  const fy=dy/len,fz=dz/len;
  function flat(x,y,z=0) {
    const ww=(x-.5)*10.97, yy=(1-y)*23.77-eyeY,zz=z-eyeZ,depth=Math.max(.5,yy*fy+zz*fz);
    return [ww/depth,(-yy*fz+zz*fy)/depth];
  }
  const frame=[[0,0],[1,0],[-.05,1.14],[1.05,1.14],[.5,.5,5.2],[.5,-.04,2.85]].map(p=>flat(...p));
  const xx=frame.map(p=>p[0]),yy=frame.map(p=>p[1]);
  const left=Math.min(...xx),right=Math.max(...xx),bottom=Math.min(...yy),top=Math.max(...yy);
  const scale=.94*Math.min(w/(right-left),h/(top-bottom));
  return (p)=>{const q=flat(...p);return [w/2+(q[0]-(left+right)/2)*scale,h/2-(q[1]-(bottom+top)/2)*scale]};
}
export function drawCourt(canvas,model,time,high=false,compact=false){
  const w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h)return;
  const dpr=Math.min(2,devicePixelRatio||1);
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
  }
  const ctx=canvas.getContext('2d'),pt=camera(w,h,high);
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle='#132e49';ctx.fillRect(0,0,w,h);
  ctx.lineCap='round';ctx.lineJoin='round';
  function path(points,stroke,thick=1,fill=''){
    ctx.beginPath();points.forEach((p,i)=>{const xy=pt(p);if(i)ctx.lineTo(...xy);else ctx.moveTo(...xy)});
    if(fill){ctx.closePath();ctx.fillStyle=fill;ctx.fill()}
    if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=thick;ctx.stroke()}
  }
  function oval(p,rx,ry,color){
    const [x,y]=pt(p);ctx.beginPath();ctx.ellipse(x,y,Math.max(.4,rx),Math.max(.4,ry),0,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();
  }
  const lines=compact?.7:1.35;
  path([[0,0],[1,0],[1,1],[0,1],[0,0]],'#d0e1e9',lines,'#20547f');
  for(const x of [.125,.875])path([[x,0],[x,1]],'#d0e1e9',lines);
  for(const y of [.231,.769])path([[.125,y],[.875,y]],'#d0e1e9',lines);
  path([[.5,.231],[.5,.769]],'#d0e1e9',lines);
  const s=model.steps.find(s=>time<s.begin+s.seconds)||model.steps.at(-1);
  const u=clamp((time-s.begin)/s.seconds);
  function figure(actor){
    const track=model.tracks[actor], pos=position(track,time);
    if(!compact) {
      const tail=Array.from({length:13},(_,i)=>position(track,Math.max(0,time-(12-i)*.12)));
      ctx.setLineDash([1,3]);path(tail,actors[actor],1.7);ctx.setLineDash([]);
    }
    const feet=pt(pos),head=pt([...pos,1.70]),hh=Math.max(compact?3.8:7,feet[1]-head[1]),ww=hh*.3;
    oval(pos,ww,.17*ww,'#0b203480');
    ctx.fillStyle=actors[actor];ctx.beginPath();ctx.roundRect(feet[0]-ww/2,feet[1]-.74*hh,ww,.74*hh,ww/2);ctx.fill();
    ctx.beginPath();ctx.arc(feet[0],feet[1]-.88*hh,.115*hh,0,2*Math.PI);ctx.fill();
  }
  const ball=ballAt(s,u);
  function layer(far){
    const trail=[];let previous=false;
    for(let i=0;i<=32;i++){
      const pp=ballAt(s,Math.max(0,u-.56)+Math.min(u,.56)*i/32);
      if((pp[1]<.5)===far){trail.push(pp);previous=true}
      else if(previous){path(trail,'#ddfc24',compact?1.2:2.4);trail.length=0;previous=false}
    }
    if(trail.length)path(trail,'#ddfc24',compact?1.2:2.4);
    const bounce=bounceTime(s);
    if(!s.intercepted&&u>=bounce && (s.to[1]<.5)===far){
      const ring=Array.from({length:17},(_,i)=>[s.to[0]+.018*Math.cos(i*Math.PI/8),s.to[1]+.009*Math.sin(i*Math.PI/8)]);
      path(ring,'#ddfc24',1.3);
    }
    for(const a of Object.keys(model.tracks))if(near(a)!==far)figure(a);
    if((ball[1]<.5)===far){
      oval([ball[0],ball[1]],compact?1.1:2.5,compact?.6:1.1,'#0d263a');
      oval(ball,compact?1.9:4,compact?1.9:4,'#ddfc24');
    }
  }
  layer(true);
  path([[-.085,.5],[-.085,.5,1.07],[.5,.5,.914],[1.085,.5,1.07],[1.085,.5]],null,0,'#d4e4eb39');
  path([[-.085,.5,1.07],[.5,.5,.914],[1.085,.5,1.07]],'#fff',compact?1:2);
  layer(false);
  return s;
}
export function mountDrill(el,scene,name){
  const model=practiceScene(scene);
  el.innerHTML='<canvas class="drill-canvas" role="img"></canvas><div class="call" aria-live="off"></div><div class="angle-switch" aria-label="Court view"><button type="button">Low</button><button type="button">High</button></div>';
  const canvas=el.querySelector('canvas'),call=el.querySelector('.call'),buttons=[...el.querySelectorAll('button')];
  canvas.setAttribute('aria-label',name+'. Practice diagram. '+scene.steps.map(s=>s.cue).join('. '));
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');
  let high=false,elapsed=0,last=0,frame=0,paused=reduce.matches,index=0,visible=true;
  function draw(){const s=drawCourt(canvas,model,Math.min(elapsed,model.duration),high);
    if(s)call.textContent=s.cue;
    buttons.forEach((b,i)=>b.setAttribute('aria-pressed',String(Boolean(i)===high)));}
  function tick(stamp){
    if(last && !paused && visible && !document.hidden)elapsed=(elapsed+Math.min(.1,(stamp-last)/1000))%(model.duration+1.05);
    last=stamp;draw();
    if(!paused&&visible&&!document.hidden)frame=requestAnimationFrame(tick);
  }
  function restart(){cancelAnimationFrame(frame);last=0;draw();if(!paused&&visible&&!document.hidden)frame=requestAnimationFrame(tick)}
  buttons.forEach((b,i)=>b.onclick=()=>{high=Boolean(i);canvas.classList.toggle('high',high);draw()});
  const toggle=()=>{
    if(reduce.matches){elapsed=model.steps[index++%model.steps.length].begin+.45;}
    else paused=!paused;
    canvas.setAttribute('aria-label',name+'. '+(paused?'Paused':'Playing')+'. '+(reduce.matches?'Next shot':'Tap to pause or play'));
    restart();
  };
  canvas.tabIndex=0;canvas.title=reduce.matches?'Next shot':'Pause or play';canvas.setAttribute('role','button');canvas.onclick=toggle;
  canvas.onkeydown=e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();toggle()}};
  const size=new ResizeObserver(draw);size.observe(canvas);
  const observer=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;restart()});observer.observe(canvas);
  document.addEventListener('visibilitychange',restart);restart();
  return ()=>{cancelAnimationFrame(frame);observer.disconnect();size.disconnect();document.removeEventListener('visibilitychange',restart)};
}
