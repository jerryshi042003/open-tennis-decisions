export function evaluateMap(model, features) {
  let id = 0;
  while (model.nodes[id][0] >= 0) {
    const [left,right,feature,threshold] = model.nodes[id];
    const x = features[feature] ?? model.fill[feature];
    id = x <= threshold ? left : right;
  }
  return {id, ...model.leaves[id]};
}
export function drawMap(model, leaf) {
  const scale=27, left=20, middle=132, x=d=>left+d*scale, y=s=>middle-s*scale;
  const depths=[0,6.4,9.1425,11.885], sides=[-4.115,-1.646,1.646,4.115];
  let cells='',labels='';
  for(let d=0;d<3;d++)for(let s=0;s<3;s++){
    const p=leaf.p[3*d+s],w=(depths[d+1]-depths[d])*scale,h=(sides[s+1]-sides[s])*scale;
    const xx=x(depths[d]),yy=y(sides[s+1]);
    cells+='<rect x="'+xx+'" y="'+yy+'" width="'+w+'" height="'+h+'" fill="#3774a0" fill-opacity="'+(.10+Math.min(.70,p*1.9)).toFixed(3)+'" stroke="white" stroke-width="1.5"/>';
    labels+='<text x="'+(xx+w/2)+'" y="'+(yy+h/2+5)+'">'+(p*100).toFixed(1)+'%</text>';
  }
  const [side,depth]=leaf.xy,mark='<circle cx="'+x(depth)+'" cy="'+y(side)+'" r="5.2" fill="#182d3e" stroke="white" stroke-width="1.5"/>';
  return '<svg class="probability-map" viewBox="0 0 360 268" role="img" aria-label="Predicted percentage in each of nine measured landing zones. Dot marks the typical landing.">'+
   '<defs><clipPath id="within-court"><rect x="'+x(0)+'" y="'+y(4.115)+'" width="'+11.885*scale+'" height="'+8.23*scale+'"/></clipPath></defs>'+
   '<g font-family="Arial,sans-serif" font-size="14" fill="#203444"><text x="20" y="16">Net</text><text x="339" y="16" text-anchor="end">Baseline</text></g>'+cells+
   '<g clip-path="url(#within-court)"><circle cx="'+x(depth)+'" cy="'+y(side)+'" r="'+model.radius_m*scale+'" fill="none" stroke="#38526a" stroke-width="1.8" stroke-dasharray="5 5"/></g>'+
   '<g text-anchor="middle" fill="#142a3b" font-family="Arial,sans-serif" font-size="16" font-weight="600">'+labels+'</g>'+mark+'</svg>';
}
