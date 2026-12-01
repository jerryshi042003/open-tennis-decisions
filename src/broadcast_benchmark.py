"""Fit small, inspectable broadcast-pixel baselines with a whole match held out in each fold.

The external archive supplies contact times, near/far identity and human stroke
labels. No original images or video are redistributed. Grouping by the original
match prevents overlapping clips or camera settings crossing a fold boundary.
"""
import argparse
import csv
import hashlib
import json
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from common import dump, gz_writer

REV='98b9eb70b0dfc60c7ae342309b466ba05d68765d'
BASE=f'https://huggingface.co/datasets/OpenSportsLab/soccernetpro-localization-tennis/resolve/{REV}/'

def get(url,path):
    if path.is_file():return
    for i in range(3):
        try:
            with urlopen(url,timeout=60) as response:
                payload=response.read()
            tmp=path.with_suffix('.partial');tmp.write_bytes(payload);tmp.replace(path)
            return
        except OSError:
            if i==2:raise
            time.sleep(2**i)

def features(frames,frame,fps,side,review):
    # Court orientation, timestamp and side of the hitter are supplied in both modes.
    # In the prediction mode the most recent pixels end 80 ms before the contact.
    offsets=[-.32,-.24,-.16,-.08] if not review else [-.16,-.08,0,.08,.16]
    index=[frame+round(dt*fps) for dt in offsets]
    if min(index)<0 or max(index)>=len(frames):return None
    # Ignore scoreboard edges. Crop the half occupied by the labeled player.
    ys=slice(3,41) if side=='far' else slice(30,78)
    sample=[frames[i][ys,8:136] for i in index]
    des=[int(side=='near')]
    for a,b in zip(sample,sample[1:]):
        diff=cv2.absdiff(a,b).astype(np.float32)
        # Global camera motion / cuts create broad residuals; a per-frame median removes the floor.
        diff=np.maximum(0,diff-np.median(diff))
        des.extend(cv2.resize(diff,(12,5),interpolation=cv2.INTER_AREA).ravel())
    return des

def one(item,folder):
    name=item['metadata']['video'];local=folder/(name+'.mp4')
    get(BASE+item['inputs'][0]['path'],local)
    cap=cv2.VideoCapture(str(local));fps=cap.get(cv2.CAP_PROP_FPS)
    if fps<=0:raise ValueError('Cannot read '+name)
    frames=[]
    while True:
        ok,im=cap.read()
        if not ok:break
        frames.append(cv2.cvtColor(cv2.resize(im,(144,80),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY))
    cap.release()
    if abs(fps-float(item['metadata']['fps_raw']))>.2:raise ValueError(f'{name}: fps {fps}')
    if abs(len(frames)-item['metadata']['num_frames'])>3:raise ValueError(f'{name}: {len(frames)} vs expected frames {item["metadata"]["num_frames"]}')
    records=[]
    for e in item['events']:
        label=e.get('comment','') or ''
        if label not in ('forehand_topspin','backhand_topspin','forehand_slice','backhand_slice'):continue
        side=e['label'].split('_')[0];frame=round(int(e['position_ms'])*fps/1000)
        past=features(frames,frame,fps,side,False);review=features(frames,frame,fps,side,True)
        if past is None or review is None:continue
        records.append((item['metadata']['base_video'],name,int(e['position_ms']),side,label,past,review))
    return records

def build(cache,out,limit):
    cache.mkdir(parents=True,exist_ok=True);ann=cache/'annotations.json';get(BASE+'annotations-localization-test.json',ann)
    groups=defaultdict(list)
    for clip in json.loads(ann.read_text())['data']:groups[clip['metadata']['base_video']].append(clip)
    selected=[]
    for uid,clips in sorted(groups.items()):
        selected.extend(sorted(clips,key=lambda row:hashlib.sha256(row['id'].encode()).hexdigest())[:limit])
    cv2.setNumThreads(1)
    rows=[]
    with ThreadPoolExecutor(3) as pool:
        for i,rec in enumerate(pool.map(lambda clip:one(clip,cache),selected)):
            rows.extend(rec)
            if i%30==0:print(i+1,'/',len(selected),'clips',len(rows),'groundstrokes',flush=True)
    # If two clips of the same broadcast show the same labeled source frame once,
    # use it once. Clip-relative IDs are still published for playback.
    unique={};offset={c['metadata']['video']:(int(c['metadata']['segment_start']),float(c['metadata']['fps_raw'])) for c in selected}
    conflicts=set()
    for r in rows:
        start,fps=offset[r[1]];key=(r[0],start+round(r[2]*fps/1000),r[3])
        if key in unique and unique[key][4]!=r[4]:conflicts.add(key)
        unique.setdefault(key,r)
    ordered=[v for k,v in unique.items() if k not in conflicts];n=len(ordered)
    meta=[dict(match=r[0],clip=r[1],time_ms=r[2],side=r[3],label=r[4]) for r in ordered]
    matches=np.array([r[0] for r in ordered]);report={}
    for task in ('wing','stroke_family'):
        names=['backhand','forehand'] if task=='wing' else ['slice','topspin'];j=0 if task=='wing' else 1
        y=np.array([names.index(r[4].split('_')[j]) for r in ordered]);per={}
        prior=np.zeros(n);preds={mode:np.zeros(n) for mode in ('pre_contact','review')}
        for mid in sorted(set(matches)):
            test=matches==mid;train=~test;prior[test]=y[train].mean()
            for mode,column in [('pre_contact',5),('review',6)]:
                x=np.array([r[column] for r in ordered],dtype=np.float32)
                model=make_pipeline(StandardScaler(),LogisticRegression(C=.02,max_iter=400,random_state=17))
                model.fit(x[train],y[train]);preds[mode][test]=model.predict_proba(x[test])[:,1]
        for mode,probs in [('majority',prior),*preds.items()]:
            guess=(probs>=.5).astype(int)
            def metrics(mask):
                a,b=y[mask],guess[mask]
                return dict(n=int(mask.sum()),accuracy=round(accuracy_score(a,b),5),balanced_accuracy=round(balanced_accuracy_score(a,b),5),log_loss=round(log_loss(a,probs[mask],labels=[0,1]),5),confusion=confusion_matrix(a,b,labels=[0,1]).tolist())
            per[mode]=dict(overall=metrics(np.ones(n,dtype=bool)),matches={mid:metrics(matches==mid) for mid in sorted(set(matches))})
            for row,p in zip(meta,probs):row[task+'_'+mode]=round(float(p),5)
        report[task]=dict(classes=names,methods=per)
    dump(out/'broadcast-audit.json',dict(source_revision=REV,per_match_limit=limit,clips=len(selected),matches=len(groups),shots=n,duplicates=len(rows)-len(unique),conflicts=len(conflicts),stroke_counts=Counter(r[4] for r in ordered),tasks=report))
    with gz_writer(out/'broadcast-predictions.csv.gz',list(meta[0])) as f:f.writerows(meta)
    print(n,'shots',[(k,{m:z['overall']['balanced_accuracy'] for m,z in v['methods'].items()}) for k,v in report.items()])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--clips-per-match',type=int,default=32)
    a=p.parse_args();build(a.cache,a.output,a.clips_per_match)
