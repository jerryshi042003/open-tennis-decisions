"""Predict a two-dimensional landing distribution from info available at contact.

Use separate whole matches to train the tree, calibrate its distance/zone
coverage, and test it. Its exported leaves are reusable in a browser.
"""
import argparse
import csv
import gzip
from collections import defaultdict
from pathlib import Path
import numpy as np
from sklearn.tree import DecisionTreeRegressor
from common import DATA, dump
from forecast import FEATURES, fold


def read(derived):
    rows=[]
    with gzip.open(derived/'tracking-shots.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            if r['row_kind']!='rally' or not r['incoming_depth'] or r['in_bounds']!='1' or r['ended_error']=='1':continue
            features=[float(r[k]) if r[k] else np.nan for k in FEATURES]
            rows.append((r['track_match'],r['hitter_id'],features,[float(r['out_side']),float(r['out_depth'])]))
    return rows


def build(derived,out):
    rows=read(derived)
    matches=np.array([r[0] for r in rows]);players=np.array([r[1] for r in rows])
    X=np.array([r[2] for r in rows],dtype='float32');coords=np.array([r[3] for r in rows]);del rows
    f=np.array([fold(m) for m in matches]);train=f>=2;cal=f==1;test=f==0
    med=np.nanmedian(X[train],axis=0);X=np.where(np.isnan(X),med,X)
    lateral=np.digitize(coords[:,0],[-1.646,1.646]);depth=np.digitize(coords[:,1],[6.40,9.1425])
    zones=depth*3+lateral
    # Normalize the coordinate targets so that squared-error splitting reflects
    # both axes and the nine class-probability estimates.
    Y=np.column_stack((np.eye(9)[zones],coords[:,0]/4.115,coords[:,1]/5.485))
    tree=DecisionTreeRegressor(max_leaf_nodes=85,min_samples_leaf=400,max_depth=10,random_state=812).fit(X[train],Y[train])
    leaves=tree.apply(X)
    prior=np.bincount(zones[train],minlength=9)/train.sum()
    def describe(mask):
        counted=np.bincount(zones[mask],minlength=9)
        return dict(n=int(mask.sum()),p=((counted+15*prior)/(mask.sum()+15)).tolist(),xy=np.median(coords[mask],axis=0).tolist())
    local={int(g):describe(train&(leaves==g)) for g in sorted(set(leaves))}
    def extract(keys,rows):
        return np.array([rows[k]['p'] for k in keys]),np.array([rows[k]['xy'] for k in keys])
    P,XY=extract(leaves,local)
    # A fixed-radius set and class set using an entirely separate match fold.
    dist=np.linalg.norm(coords-XY,axis=1);a=1-P[np.arange(len(zones)),zones]
    def q80(values):
        values=np.sort(values);return float(values[min(len(values)-1,int(np.ceil(.8*(len(values)+1)))-1)])
    radius=q80(dist[cal]);score=q80(a[cal])
    def evaluate(probs,center):
        z=zones[test];ds=np.linalg.norm(coords[test]-center,axis=1)
        return dict(top_zone_accuracy=round(float((probs.argmax(1)==z).mean()),5),top_three_accuracy=round(float((np.argsort(-probs,axis=1)[:,:3]==z[:,None]).any(1).mean()),5),median_error_m=round(float(np.median(ds)),5),mean_error_m=round(float(ds.mean()),5),cross_entropy=round(float(-np.log(probs[np.arange(len(z)),z]).mean()),5))
    global_desc=describe(train);byplayer={p:describe(train&(players==p)) for p in set(players[train])}
    for p in set(players[test])-set(byplayer):byplayer[p]=global_desc
    PP,PPXY=extract(players[test],byplayer)
    report=dict(splits={name:dict(shots=int(mask.sum()),matches=len(set(matches[mask]))) for name,mask in [('training',train),('calibration',cal),('test',test)]},
                spatial=evaluate(P[test],XY[test]),global_prior=evaluate(np.tile(prior,(test.sum(),1)),np.tile(global_desc['xy'],(test.sum(),1))),player_prior=evaluate(PP,PPXY),
                target_coverage=.8,radius_m=radius,test_radius_coverage=float((dist[test]<=radius).mean()),minimum_zone_probability=1-score,
                test_zone_set_coverage=float((a[test]<=score).mean()),mean_zones_in_set=float((P[test]>=1-score).sum(axis=1).mean()),
                zone_order='depth rows: service boxes, intermediate, deep; within each row: receiver left, middle, receiver right')
    model=dict(features=FEATURES,fill=med.tolist(),nodes=[[int(l),int(r),int(h),float(t)] for l,r,h,t in zip(tree.tree_.children_left,tree.tree_.children_right,tree.tree_.feature,tree.tree_.threshold)],
               leaves=local,radius_m=radius,minimum_zone_probability=1-score)
    cases=[dict(features=x.tolist(),leaf=int(g),p=local[int(g)]['p']) for x,g in zip(X[test][::1500],leaves[test][::1500])]
    dump(out/'spatial-map-model.json',model);dump(out/'spatial-map-audit.json',report);dump(out/'spatial-map-checks.json',cases);print(report)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('derived',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.derived,a.output)
