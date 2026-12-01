export function predict(model,x){
  const score=[...model.base];
  for(const stage of model.trees)stage.forEach((nodes,k)=>{
    let idx=0;
    for(;;){const [feature,threshold,missingLeft,left,right,value,leaf]=nodes[idx];
      if(leaf){score[k]+=value;break;}
      idx=x[feature]==null?(missingLeft?left:right):((threshold===null||x[feature]<=threshold)?left:right);
    }
  });
  if(score.length===1){const p=1/(1+Math.exp(-score[0]));return [1-p,p];}
  const max=Math.max(...score),ex=score.map(v=>Math.exp(v-max)),sum=ex.reduce((a,b)=>a+b,0);
  return ex.map(x=>x/sum);
}
