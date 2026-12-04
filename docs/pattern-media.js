import {mountDrill,practiceScene,drawCourt} from './drill-scene.js';

export function thumbnail(canvas,scene,finish=true){
  const model=practiceScene(scene);
  const shot=finish?model.steps.at(-1):model.steps[0];
  drawCourt(canvas,model,shot.begin+shot.seconds*.63,false,true);
}
function filmIdentity(film){
  const url=new URL(film.url);
  return {id:url.searchParams.get('v'),start:parseInt(url.searchParams.get('t'),10)};
}
export function posterPath(film){
  const {id,start}=filmIdentity(film);
  return './data/pattern-frames/'+id+'-'+start+'.jpg';
}
export function mediaViewer(root,p,scene){
  const films=p.film||[];
  if(!scene&&!films.length)return ()=>{};
  let index=0,mode=films.length?'film':'drill',release=()=>{};
  function refresh(){
    release();release=()=>{};
    root.replaceChildren();
    const stage=document.createElement('div');
    root.append(stage);
    if(mode==='film'){
      const f=films[index],{id,start}=filmIdentity(f);
      const btn=document.createElement('button');
      btn.type='button';btn.className='film-poster';btn.setAttribute('aria-label','Play '+f.label);
      const poster=document.createElement('img');
      poster.alt='';poster.src=posterPath(f);
      btn.append(poster);
      const play=document.createElement('span');
      play.className='play-symbol';play.setAttribute('aria-hidden','true');btn.append(play);
      stage.append(btn);
      btn.onclick=()=>{
        const player=document.createElement('iframe');
        player.className='match-player';player.title=f.label;
        player.referrerPolicy='strict-origin-when-cross-origin';
        player.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';player.allowFullscreen=true;
        const params=new URLSearchParams({autoplay:1,playsinline:1,start,end:f.endSeconds,rel:0,origin:location.origin});
        player.src='https://www.youtube.com/embed/'+id+'?'+params;
        btn.replaceWith(player);player.focus();
      };
      const caption=document.createElement('p');
      caption.className='film-caption';caption.textContent=f.label;stage.append(caption);
      if(films.length>1){
        const other=document.createElement('button');
        other.type='button';other.className='alternate-film';other.textContent=films[(index+1)%films.length].label;
        other.onclick=()=>{index=(index+1)%films.length;refresh()};stage.append(other);
      }
    }else release=mountDrill(stage,scene,p.name);
    if(films.length&&scene){
      const pick=document.createElement('div');pick.className='media-switch';pick.setAttribute('aria-label','Pattern view');
      for(const [value,label] of [['film','Match film'],['drill','Drill']]){
        const button=document.createElement('button');button.textContent=label;button.type='button';button.setAttribute('aria-pressed',String(value===mode));
        button.onclick=()=>{if(mode!==value){mode=value;refresh();root.querySelector('.media-switch [aria-pressed=true]')?.focus({preventScroll:true})}};
        pick.append(button);
      }
      root.append(pick);
    }
  }
  refresh();return ()=>{release();root.replaceChildren()};
}
