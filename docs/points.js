import {json, esc} from './query.js';
const [measured, curated, book] = await Promise.all([
  json('./data/deep-middle-points.json'), json('./data/style-cases.json'), json('./data/position-book.json.gz')
]);
const ix = Object.fromEntries(book.fields.map((v,i) => [v,i]));
const key = (m,p,s) => [m,p,s].join('|');
const details = new Map();
const selectedKeys = new Set(measured.map(r => key(r.match,r.point,r.shot)));
for (const row of book.rows) {
  const get = field => book.dictionaries[field]?.[row[ix[field]]] ?? row[ix[field]];
  const id = key(get('match'),get('point'),get('shot'));
  if (selectedKeys.has(id)) details.set(id, {stroke:get('stroke'), wing:get('wing'), reply:get('next_family'), third:get('third_family')});
}
const filmFor = r => curated.find(c => key(c.record.match,c.record.point,c.record.shot) === key(r.match,r.point,r.shot));
const points = measured.slice().sort((a,b) => Number(!!filmFor(b))-Number(!!filmFor(a)) || Number(b.hitter==='Ons Jabeur')-Number(a.hitter==='Ons Jabeur'));
const host = document.getElementById('point-map');
const x = depth => 280 + 18 * depth;
const y = side => 122 - 18 * side;
const rect = (lo,hi,left,right,fill,stroke='none') => '<rect x="'+x(lo)+'" y="'+y(right)+'" width="'+(x(hi)-x(lo))+'" height="'+(y(left)-y(right))+'" fill="'+fill+'" stroke="'+stroke+'"/>';
const line = (a,b,paint,extra='') => '<line x1="'+a[0]+'" y1="'+a[1]+'" x2="'+b[0]+'" y2="'+b[1]+'" stroke="'+paint+'" '+extra+'/>';
function diagram(r) {
  const incoming=[x(-r.incoming[1]),y(r.incoming[0])],contact=[x(-r.contact[1]),y(r.contact[0])],landing=[x(r.landing[1]),y(r.landing[0])];
  return '<svg viewBox="0 0 560 244" role="img" aria-label="Incoming bounce, racket contact and outgoing bounce projected onto the court"><rect width="560" height="244" fill="#e7edef"/>'+
    rect(-11.885,11.885,-5.485,5.485,'#bbccd3','white')+rect(-11.885,11.885,-4.115,4.115,'#a9c2ce','white')+rect(9.1425,11.885,-1.646,1.646,'#7196b0')+
    rect(-6.4,6.4,-4.115,4.115,'none','white')+line([x(-6.4),y(0)],[x(6.4),y(0)],'white')+line([x(0),y(-5.485)],[x(0),y(5.485)],'#233849','stroke-width="2"')+
    line(incoming,contact,'#334a57','stroke-width="1.8" stroke-dasharray="3 4"')+line(contact,landing,'#143b59','stroke-width="2.4"')+
    '<circle cx="'+incoming[0]+'" cy="'+incoming[1]+'" r="5.3" fill="white" stroke="#132f42" stroke-width="1.5"/>'+
    '<rect x="'+(contact[0]-4.7)+'" y="'+(contact[1]-4.7)+'" width="9.4" height="9.4" fill="#102430"/>'+
    '<circle cx="'+landing[0]+'" cy="'+landing[1]+'" r="5.3" fill="#194b71" stroke="white" stroke-width="1.3"/></svg>';
}
function render(){
  const n=Number(new URLSearchParams(location.search).get('point')||1);
  const i=Number.isInteger(n)&&n>=1&&n<=points.length?n-1:0;
  const r=points[i], d=details.get(key(r.match,r.point,r.shot)), film=filmFor(r);
  const chart='https://www.tennisabstract.com/charting/'+encodeURIComponent(r.match)+'.html';
  const event=r.match.split('-').slice(2,4).join(' · ').replaceAll('_',' ')+' '+r.match.slice(0,4);
  const lateral=Math.abs(r.landing[0]),inside=11.885-r.landing[1];
  host.innerHTML='<p class="scope">'+esc(event)+' · point '+esc(r.point)+', shot '+esc(r.shot)+'</p><h2>'+esc(r.hitter)+' against '+esc(r.receiver)+'</h2>'+diagram(r)+
    '<p class="map-key"><span>○ Incoming bounce</span><span>■ Contact</span><span>● Landing</span></p>'+
    '<p>'+esc(r.hitter)+' met the ball '+r.contact[1].toFixed(2)+' m from the net at '+r.height.toFixed(3)+' m high. The '+esc(d.stroke.toLowerCase())+' landed '+inside.toFixed(2)+' m inside the baseline and '+lateral.toFixed(2)+' m from center.</p>'+
    '<p>'+esc(film?.actual || (d.reply==='No further tracked contact'?'The record ends on this shot.':'The next tracked stroke was a '+d.reply.toLowerCase()+'.'))+' '+esc(r.hitter)+' '+(r.won?'won':'lost')+' the point.</p>'+
    (film?'<p><a target="_blank" rel="noopener" href="'+esc(film.url)+'">Watch the point ↗</a></p>':'')+
    '<div class="point-nav"><button class="plain" id="prev" '+(i===0?'disabled':'')+'>← Previous</button><span>'+(i+1)+' of '+points.length+'</span><button class="primary" id="next" '+(i===points.length-1?'disabled':'')+'>Next point →</button></div>'+
    '<p><a target="_blank" rel="noopener" href="'+chart+'">Original match chart ↗</a></p>';
  for(const [id,offset] of [['prev',-1],['next',1]])host.querySelector('#'+id).onclick=()=>{history.pushState(null,'','?point='+(i+1+offset));render();};
}
window.addEventListener('popstate',render);render();
