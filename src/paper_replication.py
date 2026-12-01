"""A public method-level replication of the 2016 STATS point-outcome task.

Four nested models use the paper's random-forest size and leaf minimum. The
checkpoint in the rally is explicit. The public data do not contain the
original private shots or their full 20 Hz player and ball trajectories.
"""
import argparse
import csv
import gzip
import hashlib
from collections import defaultdict
from pathlib import Path
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import log_loss
from common import dump,read_csv
from forecast import FEATURES,fold

def num(x):
    try:return float(x)
    except (ValueError,TypeError):return np.nan
def score(x):
    return 4. if x in ('A','AD','Ad','Adv') else {'0':0.,'15':1.,'30':2.,'40':3.}.get(x,num(x))
def build(root,derived,out):
    current='';storage=[];ends={};source={}
    with gzip.open(derived/'tracking-shots.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            mid=r['track_match']
            if mid!=current:
                current=mid
                source={p['point_ID']:p for p in read_csv(root/'tracking/play_by_play'/(mid+'_pbp.csv'))}
            if r['row_kind']!='rally' or r['in_bounds']!='1' or r['ended_error']=='1' or not r['incoming_depth']:continue
            pb=source[r['point_id']];s=int(r['shot']);serves=int(r['hitter_id']==pb['server_id'])
            xs=[num(r[k]) for k in FEATURES]
            after=[num(r[k]) for k in ('out_depth','out_side','peak','net_height','path_angle','net_side')]
            ctx=[s,serves,num(pb['serve_num']),num(pb['set_num']),num(pb['game_num']),score(pb['server_score']),score(pb['returner_score']),int(pb['is_tiebreak']=='1'),num(pb['serve_speed_kph'])]
            k=['receiver-left','middle','receiver-right'].index(r['target_lane']);incoming=xs[6]
            prev=1 if abs(incoming)<=1.646 else 0 if incoming<0 else 2
            # Three landing bands by previous bounce band form a nine-item style vocabulary.
            style=prev*3+k
            storage.append((mid,r['hitter_id'],r['season'],r['tour'],r['event'],s,r['point_id'],xs,after,ctx,style,int(r['won'])))
            ends[(mid,r['point_id'])]=max(ends.get((mid,r['point_id']),0),s)
    # Determine actual following contact from the full stream. This separates
    # the still-live evaluation subset without adding it to model features.
    follows=set()
    with gzip.open(derived/'tracking-shots.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            follows.add((r['track_match'],r['point_id'],int(r['shot'])-1))
    ids=np.array([r[1] for r in storage]);mid=np.array([r[0] for r in storage]);years=np.array([r[2] for r in storage]);tour=np.array([r[3] for r in storage])
    aus=np.array(['australian' in r[4].lower() for r in storage]);folds=np.array([fold(m) for m in mid])
    live=np.array([(r[0],r[6],r[5]) in follows for r in storage]);y=np.array([r[-1] for r in storage]);style=np.array([r[-2] for r in storage])
    raw=np.asarray([r[7] for r in storage],dtype=np.float32);after=np.asarray([r[8] for r in storage],dtype=np.float32);ctx=np.asarray([r[9] for r in storage],dtype=np.float32)
    del storage,follows,ends
    def profiles(train,targets):
        by=defaultdict(lambda:np.zeros(9));global_hist=np.bincount(style[train],minlength=9)+1
        prior=global_hist/global_hist.sum()
        for p,k in zip(ids[train],style[train]):by[p][k]+=1
        return np.stack([(by[p]+30*prior)/(by[p].sum()+30) for p in ids[targets]])
    def summarize(yt,prob,mt):
        if not len(yt):return None
        return dict(n=len(yt),matches=len(set(mt)),accuracy=round(float(((prob>=.5)==yt).mean()),5),rmse=round(float(np.sqrt(((prob-yt)**2).mean())),5),log_loss=round(float(log_loss(yt,prob,labels=[0,1])),5))
    out_data={}
    for scope,train,test in [
        ('all_match_holdout',folds>=2,folds==0),
        ('australian_open_men_match_holdout',(folds>=2)&aus&(tour=='atp'),(folds==0)&aus&(tour=='atp')),
        ('future_2021',years<'2021',years=='2021')]:
        # For each training shot compute player style from different matches.
        # At test time use the complete training history. No test match or
        # response label contributes to any style descriptor.
        style_inputs=np.zeros((len(y),9),np.float32)
        halves=np.array([int(hashlib.sha256(('style/'+m).encode()).hexdigest()[:6],16)%2 for m in mid])
        for h in (0,1):
            mask=train&(halves==h);style_inputs[mask]=profiles(train&~mask,mask)
        style_inputs[test]=profiles(train,test)
        results={};checks={};prob=np.full(test.sum(),y[train].mean())
        assert not set(mid[train]).intersection(mid[test])
        def record(key,prob):
            alive=live[test];results[key]=dict(all_observed_landings=summarize(y[test],prob,mid[test]),another_contact_followed=summarize(y[test][alive],prob[alive],mid[test][alive]))
        record('training_prior',prob)
        matrices=[('pre_contact',raw),('after_observed_bounce',np.column_stack((raw,after))),('bounce_and_style',np.column_stack((raw,after,style_inputs))),('bounce_style_score',np.column_stack((raw,after,style_inputs,ctx)))]
        for name,X in matrices:
            imp=SimpleImputer(strategy='median');a=imp.fit_transform(X[train]);b=imp.transform(X[test])
            model=RandomForestClassifier(n_estimators=40,min_samples_leaf=5,n_jobs=3,random_state=417,max_features='sqrt')
            model.fit(a,y[train]);prob=model.predict_proba(b)[:,1];record(name,prob)
            checks[name]=[list(x) for x in zip(mid[test][:8].tolist(),prob[:8].round(6).tolist())]
            print(scope,name,results[name],flush=True)
        out_data[scope]=dict(train_shots=int(train.sum()),train_matches=len(set(mid[train])),test_shots=int(test.sum()),test_matches=len(set(mid[test])),methods=results,first_eight_predictions=checks)
    dump(out/'paper-replication.json',out_data)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('derived',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();build(a.cache,a.derived,a.output)
