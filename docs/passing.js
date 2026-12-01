import {json,esc} from './query.js';
const [pairs,audit]=await Promise.all([json('./data/passing-examples.json'),json('./data/paired-passing-audit.json')]);
const host=document.querySelector('#passing');
function sketch(row){
 const scale=10,x=d=>37+d*scale,y=s=>105-s*scale;
 const cx=x(0),cy=y(Number(row.reply_from_center)),base=x(11.885+Number(row.reply_depth));
 const net=x(Number(row.reply_depth)),nearBase=x(Number(row.reply_depth)-11.885);
 const court='<rect x="'+nearBase+'" y="'+y(5.485)+'" width="'+23.77*scale+'" height="'+10.97*scale+'" fill="#b8cbd3" stroke="white"/>'+
 '<rect x="'+nearBase+'" y="'+y(4.115)+'" width="'+23.77*scale+'" height="'+8.23*scale+'" fill="#a8c1cc" stroke="white"/> '+
 '<rect x="'+(net-6.4*scale)+'" y="'+y(4.115)+'" width="'+12.8*scale+'" height="'+8.23*scale+'" fill="none" stroke="white"/>'+
 '<path d="M'+(net-6.4*scale)+' '+y(0)+'H'+(net+6.4*scale)+' M'+net+' '+y(5.485)+'V'+y(-5.485)+'" stroke="white"/>';
 const right=Math.max(320,base+14),minX=Math.min(-6,nearBase-12);
 return '<svg class="pass-diagram" viewBox="'+minX+' 18 '+(right-minX)+' 154" role="img" aria-label="Measured receiver contact and straight paths to the two opposite baseline corners">'+court+
 '<path d="M'+cx+' '+cy+'L'+base+' '+y(4.115)+'L'+base+' '+y(-4.115)+'Z" fill="#316991" fill-opacity=".18"/>'+
 '<path d="M'+base+' '+y(4.115)+'L'+cx+' '+cy+'L'+base+' '+y(-4.115)+'" fill="none" stroke="#194664" stroke-width="2"/>'+
 '<circle cx="'+cx+'" cy="'+cy+'" r="4" fill="#142b3b"/></svg>';
}
function render(){
 const n=Number(new URLSearchParams(location.search).get('pair')||1),ix=Number.isInteger(n)&&n>=1&&n<=pairs.length?n-1:0, pair=pairs[ix];
 const describe=(r,title)=>'<div><h2>'+esc(title)+'</h2>'+sketch(r)+'<p><strong>'+Number(r.corner_angle).toFixed(1)+'°</strong> to the farther baseline corner. The defender made contact '+Number(r.reply_from_center).toFixed(2)+' m from center.</p><p>'+esc(r.hitter)+' approached and '+(r.won==='1'?'won':'lost')+' the point. <a target="_blank" rel="noopener" href="https://www.tennisabstract.com/charting/'+encodeURIComponent(r.match)+'.html">Point '+r.point+', shot '+r.shot+' ↗</a></p></div>';
 host.innerHTML='<p>Compare a measured deep-middle approach with a similar incoming ball sent to a side in another match. Each dot is the defender’s next racket contact. Court ends are reflected to line up.</p><div class="pass-grid">'+
 describe(pair.deep,'Deep middle')+describe(pair.side,pair.side.destination)+'</div><div class="point-nav"><button id="prev" class="plain" '+(ix===0?'disabled':'')+'>← Previous</button><span>'+(ix+1)+' of '+pairs.length+' pairs</span><button id="next" class="primary" '+(ix===pairs.length-1?'disabled':'')+'>Next pair →</button></div>'+
 '<section><h2>Across the matched cases</h2><p>The median angle to the farther baseline corner was 12.2° after 22 deep-middle approaches and 16.9° after 53 comparable side approaches with a reply. In '+audit.corner_angle.deep_middle_lower+' of '+audit.corner_angle.comparable_cases+' cases the angle was narrower than for that shot’s own matched side approaches. The typical paired difference was '+Math.abs(audit.corner_angle.median_difference).toFixed(1)+'°. A defender can still pass short crosscourt or lob.</p><p>Did the approacher then have less distance to cover? In the '+audit.next_hitter_displacement.comparable_cases+' comparable cases with another contact by the approacher, the median difference was only '+Math.round(Math.abs(audit.next_hitter_displacement.median_difference)*100)+' cm. This measures the straight distance between racket contacts. The player’s running path is unknown.</p></section>';
 for(const [id,d] of [['prev',-1],['next',1]])document.querySelector('#'+id).onclick=()=>{history.pushState(null,'','?pair='+(ix+1+d));render();};
}
window.addEventListener('popstate',render);render();
