"""Estimate player choices on comparable balls with match-held-out calibration.

Distances and tie interpolation are shared with the browser. Both targets retain
misses or low-frequency options. No feature describes the outgoing shot.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
from sklearn.metrics import log_loss
from common import DATA,dump

# field, weight, ordinal levels. An absent level list means categorical mismatch.
DEPTH=['Service box','Midcourt','Inside baseline','Behind baseline']
SCHEMA=[('incoming_depth',3,DEPTH),('contact_depth',3,DEPTH),('contact_height',2,['Low','Middle height','High']),('contact_side',2,['Middle','Inside sideline','Outside singles sideline']),('opponent_depth',2,DEPTH),('opponent_side',1,['Middle','Inside sideline','Outside singles sideline']),('incoming_arc',1,None),('previous_stroke',2,None),('previous_approach',2,None),('wing',1,None)]
PARAMS=[(80,12,10),(180,35,20),(400,60,40)]
def fold(m):return int(hashlib.sha256(m.encode()).hexdigest()[:10],16)%5
def action(r):
    s=r['stroke'];a=r['approach']=='1'
    if s in ('Groundstroke','Slice'):return s+(' and approach' if a else ' without a marked approach')
    if s in ('Volley','Swinging volley','Half-volley','Smash'):return 'Volley or smash'
    return s
def distances(x,z):
    d=np.zeros(len(x),dtype=np.int16)
    for i,(_,w,levels) in enumerate(SCHEMA):
        if levels:
            # Unknowns match one another and otherwise incur one category step.
            known=(x[:,i]>=0)&(z[i]>=0);v=np.where(known,np.abs(x[:,i]-z[i]),x[:,i]!=z[i])
        else:v=(x[:,i]!=z[i])
        d+=w*v.astype(np.int16)
    return d
def closest(d,counts,k):
    bins=np.array([np.bincount(d,weights=counts[:,j],minlength=80) for j in range(counts.shape[1])]).T
    mass=bins.sum(1);seen=np.cumsum(mass)
    if not len(seen) or not seen[-1]:return np.zeros(counts.shape[1]),None
    if seen[-1]<=k:return counts.sum(0),int(np.flatnonzero(mass)[-1])
    edge=int(np.searchsorted(seen,k));prior=bins[:edge].sum(0);remaining=k-prior.sum()
    return prior+bins[edge]*(remaining/mass[edge]),edge
def build(folder,out):
    with gzip.open(folder/'position-book.csv.gz','rt') as f:rows=list(csv.DictReader(f))
    vocab={k:(levels if levels else sorted({r[k] for r in rows})) for k,_,levels in SCHEMA}
    def state(r):return tuple(vocab[k].index(r[k]) if r[k] in vocab[k] else -1 for k,_,_ in SCHEMA)
    labels=[sorted({action(r) for r in rows}),sorted({r['landing'] for r in rows})]
    starts=[0,len(labels[0])];nc=sum(map(len,labels))
    players=sorted({r['hitter'] for r in rows});pid={n:i for i,n in enumerate(players)}
    sims=[];groups=collections.defaultdict(lambda:np.zeros(nc,dtype=int));support=collections.Counter()
    train_matches=set()
    for r in rows:
        code=state(r);a=labels[0].index(action(r));b=labels[1].index(r['landing']);p=pid[r['hitter']];f=fold(r['match'])
        if f>=2:
            train_matches.add(r['match']);counts=groups[(p,code)];counts[a]+=1;counts[starts[1]+b]+=1;support[p]+=1
        else:sims.append((f,p,code,a,b,r['match']))
    # A single set of neighbor weights serves both multi-class response vectors.
    # closest() counts each training observation once in the distance denominator.
    arr=np.array([key[1] for key in groups]);ids=np.array([key[0] for key in groups]);Y=np.stack(list(groups.values()))
    root=Y.sum(0);locs={p:np.flatnonzero(ids==p) for p in set(ids)};rawcounts={p:Y[mask].sum(0) for p,mask in locs.items()}
    ds={};personal_cache={};sample=np.asarray([s[3:5] for s in sims]);folds=np.array([s[0] for s in sims]);ms=np.array([s[5] for s in sims])
    def smooth(c,prior,alpha):return (c+prior*alpha)/(c.sum()+alpha)
    priors=[(root[s:s+len(l)]+1)/(root[s:s+len(l)].sum()+len(l)) for s,l in zip(starts,labels)]
    allpred=[]
    for kg,kp,alpha in PARAMS:
        global_cache={};person_cache={};guess=[[],[]];background=[[],[]];habit=[[],[]]
        for _,p,code,_,_,_ in sims:
            if code not in global_cache:
                d=distances(arr,np.array(code));global_cache[code]=[closest(d,Y[:,s:s+len(l)],kg)[0] for s,l in zip(starts,labels)]
            if (p,code) not in person_cache:
                sel=locs.get(p,np.zeros(0,dtype=int));d=distances(arr[sel],np.array(code))
                person_cache[p,code]=[closest(d,Y[sel,s:s+len(l)],kp)[0] for s,l in zip(starts,labels)]
            for j,(s,l,prior) in enumerate(zip(starts,labels,priors)):
                g=smooth(global_cache[code][j],prior,4)
                guess[j].append(smooth(person_cache[p,code][j],g,alpha));background[j].append(g)
                habit[j].append(smooth(rawcounts.get(p,np.zeros(nc))[s:s+len(l)],prior,30))
        allpred.append([[np.array(a) for a in source] for source in [guess,background,habit]])
        print('validated neighbors',kg,kp,alpha,flush=True)
    report={};chosen=[]
    for j,task in enumerate(['action','landing']):
        y=sample[:,j];val=folds==1;test=folds==0;cats=len(labels[j])
        scores=[float(log_loss(y[val],pair[0][j][val],labels=np.arange(cats))) for pair in allpred]
        best=int(np.argmin(scores));chosen.append(list(PARAMS[best]));results={}
        for which,name in enumerate(['position_and_player','position_only','player_only']):
            pp=allpred[best][which][j][test];yt=y[test]
            results[name]=dict(n=len(yt),accuracy=float((pp.argmax(1)==yt).mean()),log_loss=float(log_loss(yt,pp,labels=np.arange(cats))),brier=float(((np.eye(cats)[yt]-pp)**2).sum(1).mean()),by_option={label:dict(actual=int((yt==i).sum()),mean_predicted=float(pp[:,i].mean()),recall=float((pp.argmax(1)[yt==i]==i).mean()) if (yt==i).any() else None) for i,label in enumerate(labels[j])})
        report[task]=dict(params=PARAMS[best],validation_log_losses=scores,validation_shots=int(val.sum()),test_matches=len(set(ms[test])),scores=results)
    obj=dict(schema=[[k,w,bool(levels),vocab[k]] for k,w,levels in SCHEMA],players=players,labels=labels,params=chosen,
             training_matches=len(train_matches),training_shots=sum(support.values()),rows=[[p,*code,*counts.tolist()] for (p,code),counts in groups.items()])
    out.mkdir(exist_ok=True,parents=True);(out/'style-neighbors.json.gz').write_bytes(gzip.compress(json.dumps(obj,separators=(',',':')).encode(),compresslevel=7,mtime=0))
    dump(out/'style-audit.json',report)
    checks=[]
    for i in range(0,len(sims),max(1,len(sims)//20)):
        _,p,code,*_=sims[i];checks.append(dict(player=players[p],state=code,probabilities=[allpred[PARAMS.index(tuple(chosen[j]))][0][j][i].tolist() for j in (0,1)]))
    dump(out/'style-checks.json',checks)
    print('trained',obj['training_shots'],'events',len(train_matches),'matches',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('data',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.data,a.output)
