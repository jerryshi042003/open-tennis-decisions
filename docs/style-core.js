export function encodeState(model,record){
 return model.schema.map(([name,weight,ordinal,vocab])=>vocab.indexOf(String(record[name])));
}
export function estimateStyles(model,code,player){
 const L=model.schema.length,P=model.players.indexOf(player),sizes=model.labels.map(a=>a.length),offsets=[0,sizes[0]],C=sizes[0]+sizes[1];
 const bins=()=>Array.from({length:80},()=>new Float64Array(C));
 const all=bins(),personal=bins(),totals=new Float64Array(C);let own=0;
 for(const row of model.rows){
   let d=0;for(let i=0;i<L;i++){
     const [,w,ordinal]=model.schema[i],a=row[1+i],b=code[i];
     d+=w*(ordinal&&a>=0&&b>=0?Math.abs(a-b):Number(a!==b));
   }
   const count=row.slice(L+1);
   for(let c=0;c<C;c++){const n=count[c];totals[c]+=n;all[d][c]+=n;if(row[0]===P)personal[d][c]+=n;}
   if(row[0]===P)for(let c=0;c<sizes[0];c++)own+=count[c];
 }
 function nearest(b,off,n,k){
   const out=new Float64Array(n);let used=0,edge=null;
   for(let d=0;d<b.length&&used<k;d++){
     const a=b[d];let mass=0;for(let i=0;i<n;i++)mass+=a[off+i];
     if(!mass)continue;const weight=Math.min(1,(k-used)/mass);used+=weight*mass;edge=d;
     for(let i=0;i<n;i++)out[i]+=weight*a[off+i];
   }
   return {counts:out,used,edge};
 }
 return model.params.map(([kg,kp,alpha],j)=>{
   const off=offsets[j],n=sizes[j],global=nearest(all,off,n,kg),p=nearest(personal,off,n,kp),sum=totals.slice(off,off+n).reduce((a,b)=>a+b,0);
   const probs=Array.from({length:n},(_,i)=>{
     const prior=(totals[off+i]+1)/(sum+n);const g=(global.counts[i]+4*prior)/(global.used+4);
     return (p.counts[i]+g*alpha)/(p.used+alpha);
   });
   return {probs,own,personalCount:p.used,playerDistance:p.edge,backgroundCount:global.used};
 });
}
