"""Fit two pre-contact baselines and an interpretable public forecast on held-out matches."""
import argparse
import csv
import gzip
import hashlib
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import log_loss
from common import DATA, dump

FEATURES=['hit_depth','hit_side','hit_height','previous_hit_depth','previous_hit_side','incoming_depth','incoming_side','incoming_peak','incoming_net']
LANES=['receiver-left','middle','receiver-right']

def fold(mid):
    return int(hashlib.sha256(mid.encode()).hexdigest()[:10],16)%5

def metrics(y,probs):
    labels=np.arange(probs.shape[1]);one_hot=np.eye(len(labels))[y]
    return dict(n=len(y),accuracy=float((probs.argmax(axis=1)==y).mean()),
                log_loss=float(log_loss(y,probs,labels=labels)),brier=float(np.square(probs-one_hot).sum(1).mean()))

def serialize(model):
    def nodes(pred):
        return [[int(n['feature_idx']),float(n['num_threshold']) if np.isfinite(n['num_threshold']) else None,bool(n['missing_go_to_left']),int(n['left']),int(n['right']),float(n['value']),bool(n['is_leaf'])] for n in pred.nodes]
    return {'features':FEATURES,'base':model._baseline_prediction.ravel().tolist(),'trees':[[nodes(tree) for tree in step] for step in model._predictors]}

def fit(train, test, task):
    X, y, ids, match_ids=train
    Xt, yt, idst, mt=test
    classes=np.arange(max(y)+1);prior=np.bincount(y,minlength=len(classes))/len(y)
    player_counts={}
    for i,k in zip(ids,y):
        hist=player_counts.setdefault(i,np.zeros(len(classes)));hist[k]+=1
    peer=np.stack([(player_counts.get(i,np.zeros(len(classes)))+40*prior)/(sum(player_counts.get(i,()))+40) for i in idst])
    model=HistGradientBoostingClassifier(max_iter=75,max_leaf_nodes=15,learning_rate=.10,min_samples_leaf=65,
                                         l2_regularization=1,early_stopping=False,random_state=104)
    model.fit(X,y);pred=model.predict_proba(Xt)
    report=dict(train_shots=len(y),test_shots=len(yt),train_matches=len(set(match_ids)),test_matches=len(set(mt)),
                global_prior=metrics(yt,np.tile(prior,(len(yt),1))),player_prior=metrics(yt,peer),spatial_model=metrics(yt,pred))
    # Resample complete test matches when estimating improvement in accuracy.
    totals={}
    for mid,a,b in zip(mt,pred.argmax(axis=1)==yt,peer.argmax(axis=1)==yt):
        t=totals.setdefault(mid,[0,0]);t[0]+=int(a)-int(b);t[1]+=1
    arr=np.array(list(totals.values()));rng=np.random.default_rng(819)
    sims=arr[rng.integers(0,len(arr),(1500,len(arr)))].sum(axis=1)
    report['accuracy_gain_vs_player_95_match_bootstrap']=np.quantile(sims[:,0]/sims[:,1],[.025,.975]).tolist()
    buckets=[]
    for lo in np.arange(0,1,.1):
        mask=(pred.max(1)>=lo)&(pred.max(1)<lo+.1)
        if mask.any():buckets.append(dict(n=int(mask.sum()),confidence=float(pred[mask].max(1).mean()),correct=float((pred[mask].argmax(1)==yt[mask]).mean())))
    report['confidence_bins']=buckets
    return report,serialize(model),[dict(features=[None if np.isnan(z) else float(z) for z in x],probabilities=probs.tolist()) for x,probs in zip(Xt[::max(1,len(Xt)//50)],pred[::max(1,len(Xt)//50)])]

def build(cache,output):
    features=[]; actions=[]; wins=[];ids=[];match_ids=[];folds=[]
    with gzip.open(cache/'tracking-shots.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            if r['row_kind']!='rally' or not r['incoming_depth']:continue
            features.append([float(r[k]) if r[k] else np.nan for k in FEATURES]);wins.append(int(r['won']))
            actions.append(LANES.index(r['target_lane']) if r['target_lane'] and r['ended_error']=='0' else -1)
            ids.append(r['hitter_id']);mid=r['track_match'];match_ids.append(mid);folds.append(fold(mid))
    X=np.asarray(features,dtype=np.float32);countries=np.asarray(ids);matches=np.asarray(match_ids);f=np.asarray(folds)
    reports={};models={};checks={}
    for task,target in [('landing',actions),('point_win',wins)]:
        y=np.asarray(target);train=(f!=0)&(y>=0);test=(f==0)&(y>=0)
        assert not set(matches[train]).intersection(matches[test])
        def subset(mask):return X[mask],y[mask],countries[mask],matches[mask]
        reports[task],models[task],checks[task]=fit(subset(train),subset(test),task)
    dump(output/'forecast-audit.json',reports);dump(output/'forecast-models.json',models);dump(output/'forecast-checks.json',checks)
    print(reports,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.output)
