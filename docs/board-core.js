import {norm} from './query.js';
export const states={
  short_attack:{title:'An attackable short ball',explain:'The incoming ball bounced in the service box. The player hit a groundstroke or slice inside the baseline and followed it in. The opponent’s last contact was at least 9.14 m from the net, with no approach marked.',filters:{incoming_depth:['Service box'],approach:[1],contact_depth:['Service box','Midcourt','Inside baseline'],stroke:['Groundstroke','Slice'],opponent_depth:['Inside baseline','Behind baseline'],previous_approach:[0]}},
  short_approach:{title:'A short ball followed to net',explain:'The incoming ball bounced in the service box and the next shot was marked as an approach.',filters:{incoming_depth:['Service box'],approach:[1]}},
  chase_drop:{title:'A player reached a drop shot',explain:'The previous charted stroke was a drop shot. The receiver made another tracked contact.',filters:{previous_stroke:['Drop shot']},first:'direction'},
  wide_forehand:{title:'A forehand from outside the singles sideline',explain:'The hitter contacted the ball beyond the singles sideline and the chart identified a forehand.',filters:{contact_side:['Outside singles sideline'],wing:['Forehand']}},
  all:{title:'A charted rally contact',explain:'Each observation links a point chart to measured ball tracking. Serves and service returns are excluded.',filters:{}}
};
export const cues={
 low:{field:'contact_height',values:['Low'],label:'contact at or below 0.65 m'},high:{field:'contact_height',values:['High'],label:'contact at or above 1.40 m'},waist:{field:'contact_height',values:['Middle height'],label:'contact between 0.65 and 1.40 m'},
 short:{field:'incoming_depth',values:['Service box'],label:'incoming bounce in the service box'},deep:{field:'incoming_depth',values:['Inside baseline'],label:'incoming bounce in the deep band'},
 approach:{field:'approach',values:[1],label:'charted approach'},back:{field:'approach',values:[0],label:'no approach marked'},wide:{field:'contact_side',values:['Outside singles sideline'],label:'contact outside the singles sideline'},
 opponent_wide:{field:'opponent_side',values:['Outside singles sideline'],label:'opponent’s last contact outside the sideline'},opponent_net:{field:'opponent_depth',values:['Service box'],label:'opponent’s last contact in the service box'},
 inside:{field:'contact_depth',values:['Service box','Midcourt','Inside baseline'],label:'contact inside the baseline'},behind:{field:'contact_depth',values:['Behind baseline'],label:'contact behind the baseline'},
 loop:{field:'incoming_arc',values:['At least 3 m'],label:'incoming pre-bounce apex at least 3 m'},fh:{field:'wing',values:['Forehand'],label:'forehand contact'},bh:{field:'wing',values:['Backhand'],label:'backhand contact'},
 after_drop:{field:'previous_stroke',values:['Drop shot'],label:'following a drop shot'},after_approach:{field:'previous_approach',values:[1],label:'following an approach'}
};
export const contextLabels={
 break:'a break point',facing_break:'the hitter serving to save a break point',holding_break:'the hitter returning on a break point',
 set:'a set point',match:'a match point',tiebreak:'a tiebreak',deuce:'serve from the deuce court',ad:'serve from the ad court',
 first:'first-serve point',second:'second-serve point',third:'third shot of the point',fifth:'fifth shot of the point',
 serving:'hitter was the server',returning:'hitter was the returner'
};
function meetsContext(context,tests,shot){
 if(!context)return false;
 const server=shot%2===1;
 const flags={break:context[4]===1,facing_break:context[4]===1&&server,holding_break:context[4]===1&&!server,set:!!context[5],match:!!context[6],tiebreak:context[3]===1,deuce:context[2]==='deuce',ad:context[2]==='ad',first:context[1]===1,second:context[1]===2,third:shot===3,fifth:shot===5,serving:server,returning:!server};
 return tests.every(key=>flags[key]);
}
export function filterBook(book,catalog,params,scoreBook={}){
 const idx=Object.fromEntries(book.fields.map((v,i)=>[v,i]));
 const get=(r,k)=>book.dictionaries[k]?.[r[idx[k]]]??r[idx[k]];
 const state=states[params.get('state')]||states.short_attack;
 const contexts=(params.get('context')||'').split(',').filter(k=>contextLabels[k]);
 const criteria=Object.entries(state.filters);const custom=(params.get('cues')||'').split(',').filter(k=>cues[k]);
 criteria.push(...custom.map(k=>[cues[k].field,cues[k].values]));
 const player=params.get('player'),opponent=params.get('opponent'),tour=params.get('tour'),surface=params.get('surface'),year=params.get('year'),event=params.get('event');
 const allowed=book.dictionaries.match.map(mid=>{
   const m=catalog[mid]||{};return (!opponent||m.players?.some(p=>norm(p)===norm(opponent)))&&(!tour||m.tour===tour)&&(!surface||norm(m.surface)===norm(surface))&&(!year||mid.startsWith(year))&&(!event||norm(m.event).includes(norm(event)));
 });
 const rows=book.rows.filter(r=>allowed[r[idx.match]]&&(!player||norm(get(r,'hitter'))===norm(player))&&(!opponent||norm(get(r,'hitter'))!==norm(opponent))&&criteria.every(([k,vs])=>vs.includes(get(r,k)))&&(!contexts.length||meetsContext(scoreBook[get(r,'match')]?.[get(r,'point')],contexts,get(r,'shot'))));
 return {get,rows,state,custom,contexts,idx};
}
export function grouped(rows,key,get){
 const groups=new Map();
 for(const r of rows){const choice=get(r,key);if(!groups.has(choice))groups.set(choice,{label:choice,n:0,won:0,matches:new Set(),players:new Set()});
 const g=groups.get(choice);g.n++;g.won+=get(r,'won');g.matches.add(get(r,'match'));g.players.add(get(r,'hitter'));}
 return [...groups.values()].sort((a,b)=>b.n-a.n||a.label.localeCompare(b.label));
}
