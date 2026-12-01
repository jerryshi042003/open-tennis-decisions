import {questions} from './questions.js';
export const norm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
export const pct=(n,d)=>d?(100*n/d).toFixed(1)+'%':'—';
export const num=n=>Number(n).toLocaleString('en-US');
export const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const cache=new Map();
export function json(url){
  if(!cache.has(url)) cache.set(url,(async()=>{
    const r=await fetch(url); if(!r.ok)throw new Error(r.status+' '+url);
    if(url.endsWith('.gz')){
      const bytes=new Uint8Array(await r.arrayBuffer());
      if(bytes[0]===31&&bytes[1]===139)return JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text());
      return JSON.parse(new TextDecoder().decode(bytes));
    }
    return r.json();
  })().catch(e=>{cache.delete(url);throw e;}));
  return cache.get(url);
}
function namedPlayers(q,names) {
  let text=' '+norm(q)+' ';
  const aliases={'rafa':'rafael nadal','novak':'novak djokovic','coco':'coco gauff','iga':'iga swiatek','serena':'serena williams','venus':'venus williams'};
  for(const [alias,full] of Object.entries(aliases)) if(text.includes(' '+alias+' ')&&!text.includes(' '+full+' ')) text=text.replace(' '+alias+' ',' '+full+' ');
  const choices=new Map(),picks=[];
  for(const name of names){
    const clean=norm(name),last=clean.split(' ').at(-1);
    if(!clean)continue;
    if(text.includes(' '+clean+' '))picks.push({name,pos:text.indexOf(' '+clean+' ')});
    if(last.length>=3&&text.includes(' '+last+' ')){
      if(!choices.has(last))choices.set(last,[]);
      choices.get(last).push(name);
    }
  }
  for(const [surname,options] of choices){
    if(picks.some(p=>norm(p.name).endsWith(' '+surname)))continue;
    if(surname==='cross'&&/\b(go|goes|going|went|hit|hits|play|plays|played) cross\b|\bcross court\b/.test(text))continue;
    if(options.length>1)return {error:'Which '+surname+'? Use a full name, such as '+options.slice(0,4).join(' or ')+'.'};
    picks.push({name:options[0],pos:text.indexOf(' '+surname+' ')});
  }
  return {picks:picks.sort((a,b)=>a.pos-b.pos).map(p=>p.name)};
}
function keyFor(q){
  const v=/\b(video|film|footage|annotators)\b/.test(q);
  if(/rebound|after (?:the )?bounce|skid|stay(?:ed)? low/.test(q)){
    if(/slice/.test(q))return 'slice_rebound';
    if(/approach/.test(q))return 'approach_rebound';
    if(/groundstroke/.test(q))return 'groundstroke_rebound';
    if(/skid|shallow|stay(?:ed)? low/.test(q))return 'low_shallow_rebound';
    if(/after.*low|repl.*low/.test(q))return 'low_rebound_reply';
    if(/after.*high|repl.*high/.test(q))return 'high_rebound_reply';
    return 'rebound_height';
  }
  if(/serv(e|ing)/.test(q)&&/how fast|speed|pace/.test(q))return 'tracked_serve_pace';
  if(/serv(e|ing)/.test(q)&&/spin|kick|slice|style|type of serve/.test(q))return /body/.test(q)?'tracked_body_serve_style':'tracked_serve_style';
  if(/body/.test(q)&&/serve/.test(q)&&/reply|return wing|which wing/.test(q))return 'body_serve_reply';
  if(/first serve/.test(q)&&!/approach|drop/.test(q))return 'first_serve';
  if(/second serve/.test(q)&&!/approach|drop/.test(q))return 'second_serve';
  if(/deep middle/.test(q)&&/came back|comes back|next|repl|afterward/.test(q))return 'deep_middle_next';
  if(/(?:take away|cut off|narrow|restrict|reduce).*(?:angle|pass)|(?:angle|pass).*deep middle/.test(q))return 'passing-study';
  if(/body/.test(q)&&/approach/.test(q))return 'body_approach_pilot';
  if(/\b(slid(e|ing)|footwork|grip|stance)\b/.test(q))return 'unmeasured-slide';
  if(/\bbody\b/.test(q))return /serve/.test(q)&&!/(approach|short ball|drop)/.test(q)?'body_serve':'body_corridor';
  if(/speed|how fast|pace|km h|mph/.test(q))return /approach|coming in/.test(q)?'approach_pace':/drop/.test(q)?'drop_reply_pace':'measured_pace';
  if(/rpm|spin/.test(q))return /(drop|approach|serve|loop)/.test(q)?'unmeasured-spin':'final_spin';
  if(/drop/.test(q)){
    const reply=/after|repl|retriev|chas|reach|answer|respond|against|off a drop/.test(q);
    if(reply&&/(what (kind|type)|stroke|slice|lob|counterdrop)/.test(q))return v?'video_drop_reply_type':'drop_reply_type';
    if(reply)return v?'video_drop_reply':/land|track|measur|bounce/.test(q)?'measured_drop_reply':'drop_reply';
    if(/itself|hit (the |their |a )?drop|aim|plac|original/.test(q))return v?'video_drop_direction':/backhand|forehand|target/.test(q)?'drop_target':'drop_direction';
    return 'clarify-drop';
  }
  if(/loop|high arc|high bouncing|height of the flight/.test(q)&&!/approach/.test(q))return 'high_arc_incoming';
  if(/high (ball|contact)|shoulder high/.test(q))return 'high_contact';
  if(/low (ball|contact)|knee high/.test(q))return 'low_contact';
  if(/outside|stretched|wide contact|pulled wide/.test(q))return 'outside_sideline';
  if(/pass|against .*approach/.test(q))return /direction|which way|cross|line/.test(q)?'pass_direction':'pass_choice';
  if(/opponent.*(net|forward)/.test(q))return 'opponent_last_at_net';
  if(/(what came back|two shots|sequence|chess|next move)/.test(q))return 'short_return_line';
  if(/short/.test(q)){
    if(/how often.*(net|approach|come in|came in)|frequency.*approach/.test(q))return /return/.test(q)?'short_return_net':'short_come_in';
    if(/approach|com(e|ing) in|came in|follow.*net/.test(q))return /return/.test(q)?'short_return_approach':'short_approach';
    return /return/.test(q)?'short_return':'short_ball';
  }
  if(/approach|coming in|came in/.test(q)){
    if(/angle/.test(q))return 'approach_angle';
    if(/arc|height|how high/.test(q))return 'approach_arc';
    if(/came back|actually.*(backhand|forehand)|reply wing/.test(q))return 'approach_followup';
    if(/stroke|slice|what type/.test(q))return 'approach_stroke';
    return v?'video_approach':/deep|land|middle/.test(q)?'measured_approach':'chart_approach';
  }
  if(/deep.*(incoming|ball)|incoming.*deep/.test(q))return 'deep_incoming';
  if(/how precise|nine zones|nine landing|two dimensional|exact landing|where exactly|landing map/.test(q))return 'map';
  if(/forecast|predict|position/.test(q))return 'forecast';
  return '';
}
export function interpret(raw,names){
  const q=norm(raw),exact=Object.keys(questions).find(k=>norm(questions[k][0])===q);
  const cueKeys=[];
  const add=(pattern,cue)=>{if(pattern.test(q))cueKeys.push(cue);};
  add(/\blow\b|knee high/,'low');add(/\bhigh (?:short |incoming )?(?:ball|contact)|shoulder high/,'high');
  add(/waist|mid height/,'waist');add(/short (?:high |low )?(?:ball|bounce)|short and|short approaches?|short returns?|short forehand|short backhand/,'short');
  add(/approach|coming in|comes? in|came in|followed? (?:it |the ball )?in/,'approach');
  if(/stay(?:ed)? back|didn t come in/.test(q)){const a=cueKeys.indexOf('approach');if(a>=0)cueKeys.splice(a,1);cueKeys.push('back');}add(/opponent.{0,30}(?:outside|pulled wide|was wide)/,'opponent_wide');
  if(!cueKeys.includes('opponent_wide'))add(/outside (?:the )?(?:singles )?sideline|pulled wide|stretched wide/,'wide');
  add(/opponent.{0,28}(?:at net|at the net|near the net)/,'opponent_net');add(/inside (?:the )?baseline|stepped inside/,'inside');
  add(/behind (?:the )?baseline/,'behind');add(/looping|high arc|looped/,'loop');
  add(/(?:from|on|with|hit|short|wide|low|high) (?:a |the |his |her )?forehand(?! side)/,'fh');
  add(/(?:from|on|with|hit|short|wide|low|high) (?:a |the |his |her )?backhand(?! side)/,'bh');
  add(/after (?:a |the )?drop|retriev.*drop|chas.*drop/,'after_drop');
  const contexts=[];
  const ctx=(test,value)=>{if(test.test(q))contexts.push(value);};
  if(/break ?point/.test(q))contexts.push(/fac(?:e|ed|ing)|sav(?:e|ed|ing)|defend/.test(q)?'facing_break':/holding|convert/.test(q)?'holding_break':'break');
  ctx(/set ?point/,'set');ctx(/match ?point/,'match');ctx(/tie ?break/,'tiebreak');
  ctx(/deuce (?:court|side)/,'deuce');ctx(/ad (?:court|side)/,'ad');
  ctx(/first serve/,'first');ctx(/second serve/,'second');ctx(/third (?:shot|ball)|serve plus one/,'third');ctx(/fifth (?:shot|ball)|serve plus two/,'fifth');
  ctx(/when (?:he|she|they) (?:was |were )?serving|as (?:the )?server/,'serving');
  ctx(/as (?:the )?returner/,'returning');
  const withScore=contexts.length>0&&(!/serv(?:e|ing).*body|how fast|pace|speed|rpm|serve style/.test(q))&&(!exact)&&(!/^where did (?:first|second) serves/.test(q))&&(/break ?point|set ?point|match ?point|tie ?break|deuce (?:court|side)|ad (?:court|side)|third (?:shot|ball)|fifth (?:shot|ball)|serve plus|short|drop|approach|rally/.test(q));
  const firstKey=exact||keyFor(q);
  const bookScope=/follow (?:a|the) point|decision tree|attackable|play out|from this position/.test(q);
  const measuredCompound=!exact&&cueKeys.length>=2&&!/rebound|skid|how fast|pace|speed|body|spin|rpm|slid|footwork|how often|angle|return|came back|deep middle.*next|compare|loop height/.test(q);
  const sameBall=/same (?:ball|position|situation)|would (?:federer|nadal|djokovic|osaka).* (?:do|hit)/.test(q);
  const key=sameBall?'styles':bookScope||measuredCompound||withScore?'board':firstKey;
  const state=/attackable/.test(q)?'short_attack':bookScope&&!cueKeys.length?'short_attack':'all';
  const frequencyApproach=/how (?:often|frequently)|what (?:percent|share)|come in or|came in or|approach or/.test(q)&&/came in|com(?:e|ing) in|approach|go to (?:the )?net/.test(q)&&!/middle|forehand side|backhand side|body|crosscourt|down the line/.test(q);
  if(frequencyApproach&&key==='board'){for(const k of ['approach','back']){const j=cueKeys.indexOf(k);if(j>=0)cueKeys.splice(j,1);}}
  const measure=frequencyApproach?'commitment':/what (?:stroke|type)|stroke type|which stroke/.test(q)?'stroke':/down the line|crosscourt|direction/.test(q)?'direction':'landing';
  if(!exact&&/on the run|after (?:two|three) shots/.test(q))return {error:'This wording needs a running-speed or earlier sequence filter that the live lookup does not yet support.'};
  if(!exact&&contexts.some(v=>['break','facing_break','holding_break','set','match','tiebreak','deuce','ad'].includes(v))&&(!withScore||/body|pace|speed|rpm|spin|slide/.test(q)))return {error:'Score filters are available for linked rally shots, stroke choices and measured landings. Try “short approaches on break points”.'};
  if(!key)return {error:'I couldn’t match that situation. Try a short ball, an approach, a drop-shot reply, a high contact or a player outside the sideline.'};
  const people=namedPlayers(q,names);
  if(people.error)return people;
  if(people.picks.length>2)return {error:'Use one hitter and one opponent, or compare two hitters.'};
  const [first,second]=people.picks;const compare=Boolean(second&&(/compare|versus their|difference between/.test(q)||(/\band\b/.test(q)&&!/\b(?:against|vs|versus|opponent)\b/.test(q))));
  const against=/\b(against|opponent|vs|versus)\b/.test(q);
  if(second&&!compare&&!against&&key!=='styles')return {error:'Use “compare” for two hitters, or “against” for a matchup.'};
  const onlyOpponent=first&&!second&&against&&new RegExp('(?:against|vs|versus) (?:[a-z]+ ){0,3}'+norm(first).split(' ').at(-1)+'\\b').test(q);
  const event=(/wimbledon/.test(q)?'Wimbledon':/roland garros|french open/.test(q)?'Roland Garros':/australian open|\bao\b/.test(q)?'Australian Open':/us open/.test(q)?'US Open':'');
  const ranking=/\bwho\b|which players|rank players|most often by player/.test(q)&&/used|go|went|hit|approach|rank|most often|body serve/.test(q);
  const choice=/deep middle/.test(q)?'Deep middle':/backhand side|to the backhand/.test(q)?'Backhand side':/forehand side|to the forehand/.test(q)?'Forehand side':/body/.test(q)?'Body':/crosscourt|cross court|(?:go|goes|going|went|hit|hits|play|plays|played) cross\b/.test(q)?'Crosscourt':'';
  if(ranking&&withScore)return {error:'The player ranking uses all scores. To filter by score, name a hitter or ask for the choices across all hitters.'};
  return {key:ranking&&firstKey?firstKey:key,other:second||'',state,cues:cueKeys.join(','),context:contexts.join(','),measure,view:ranking?'players':'',choice,event,player:onlyOpponent?'':first||'',opponent:onlyOpponent?first:(!compare&&second)||'',compare:compare?second:'',
    tour:/\bwta\b|\bwomen\b/.test(q)?'w':/\batp\b|\bmen\b/.test(q)?'m':'',
    surface:['clay','hard','grass','carpet'].find(x=>q.includes(x))||'',year:(q.match(/\b(?:19|20)\d{2}\b/)||[])[0]||''};
}
export function unpack(data,catalog,filter){
  const totals=data.choices.map(()=>[0,0]),byMatch=new Map(),players=new Set(),byPlayer=new Map();
  for(const [mi,pi,...vals] of data.rows){
    const mid=data.matches[mi],m=catalog[mid]||{},p=data.players[pi];
    if(filter.player&&norm(p)!==norm(filter.player))continue;
    if(filter.opponent&&(norm(p)===norm(filter.opponent)||!m.players?.some(x=>norm(x)===norm(filter.opponent))))continue;
    let tour=m.tour||'';if(tour==='atp')tour='m';if(tour==='wta')tour='w';
    if(filter.tour&&filter.tour!==tour)continue;
    const event=norm(m.event);
    const surface=m.surface?norm(m.surface):event.includes('roland garros')?'clay':event.includes('wimbledon')?'grass':/australian open|us open/.test(event)?'hard':'';
    if(filter.surface&&surface!==filter.surface)continue;
    if(filter.event&&!event.includes(norm(filter.event)))continue;
    if(filter.year&&!String(m.year||m.date||mid).startsWith(filter.year))continue;
    players.add(p);
    if(!byPlayer.has(p))byPlayer.set(p,{player:p,total:0,matches:new Set(),options:new Map()});
    const hitter=byPlayer.get(p);hitter.matches.add(mid);
    if(!byMatch.has(mid))byMatch.set(mid,{mid,n:0,options:new Map()});
    const match=byMatch.get(mid);
    for(let i=0;i<vals.length;i+=3){
      const [j,n,w]=vals.slice(i,i+3);hitter.total+=n;hitter.options.set(j,(hitter.options.get(j)||0)+n);totals[j][0]+=n;totals[j][1]+=w;match.n+=n;match.options.set(j,(match.options.get(j)||0)+n);
    }
  }
  return {opts:data.choices.map((label,j)=>({j,label,n:totals[j][0],won:totals[j][1]})).filter(x=>x.n).sort((a,b)=>b.n-a.n),
    matches:[...byMatch.values()].sort((a,b)=>b.n-a.n||a.mid.localeCompare(b.mid)),total:totals.reduce((n,a)=>n+a[0],0),players:players.size,byPlayer};
}
