"""Screen three complete broadcasts for the main high end-court camera at 1 Hz.

The operator supplies three example views per match. Here they come from the
middle of the first three F3Set reference clips. The 48 independently reviewed
seconds in each held-out match never train that match's decision rule.
"""
import argparse
import csv
import json
import subprocess
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from common import ROOT, dump, gz_writer

VIDEOS = ('9slLFh6h8a0', 'Lg2_-XjjvyY', 'MG-RjlqyaJI')


def descriptor(frame):
    small = cv2.resize(frame, (40, 24), interpolation=cv2.INTER_AREA).astype('float32') / 255
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    edge = cv2.Sobel(gray, cv2.CV_32F, 0, 1) ** 2 + cv2.Sobel(gray, cv2.CV_32F, 1, 0) ** 2
    return small, gray, np.sqrt(edge)


def match_features(frame, reference):
    rgb, gray, edge = descriptor(frame)
    rows = []
    for color, light, pattern in reference:
        v = []
        for ys in (slice(1, 9), slice(9, 17), slice(17, 23)):
            region = (ys, slice(3, 37))
            delta = np.abs(rgb[region] - color[region]).mean(axis=2)
            v.extend([np.mean(delta), np.mean(delta < .11)])
            for a,b in ((gray[region], light[region]),(edge[region], pattern[region])):
                a = a - a.mean()
                b = b - b.mean()
                v.append((a*b).sum() / max(float(np.linalg.norm(a) * np.linalg.norm(b)), 1e-6))
        rows.append(v)
    return np.median(rows, axis=0)


def frames(source, cached):
    if cached and cached.is_file():
        cap = cv2.VideoCapture(str(cached))
        try:
            while True:
                ok,frame = cap.read()
                if not ok:break
                yield frame
        finally:cap.release()
        return
    command = ['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(source),'-an','-vf','fps=1,scale=160:90','-pix_fmt','bgr24','-f','rawvideo','pipe:1']
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        while data := proc.stdout.read(160*90*3):
            if len(data)!=160*90*3:raise RuntimeError('Truncated frame')
            yield np.frombuffer(data,dtype=np.uint8).reshape(90,160,3)
        if proc.wait():raise RuntimeError('ffmpeg failed')


def build(cache, out, sampled):
    folder=cache/'f3/data/f3set-tennis'
    catalog={r['yt_id'].split('&')[0]:r for r in csv.DictReader((folder/'videos.csv').open())}
    clips=json.loads((folder/'test.json').read_text())
    labels=defaultdict(dict)
    for r in csv.DictReader((ROOT/'annotations/broadcast-camera-review.csv').open()):
        labels[r['video']][int(r['source_second'])]=int(r['high_end_court_view'])
    inputs={};meta={}
    for video in VIDEOS:
        source=cache/'video'/(video+'.mp4')
        cap=cv2.VideoCapture(str(source));fps=cap.get(cv2.CAP_PROP_FPS);length=cap.get(cv2.CAP_PROP_FRAME_COUNT)/fps
        rally_ranges=sorted((tuple(int(t) for t in c['video'].rsplit('_',2)[1:]) for c in clips if c['video'].rsplit('_',2)[0]==catalog[video]['video_name']))
        exemplars=[round((a+b)/2) for a,b in rally_ranges[:3]]
        references=[]
        for index in exemplars:
            cap.set(cv2.CAP_PROP_POS_FRAMES,index);ok,f=cap.read()
            if not ok:raise RuntimeError('Missing reference frame')
            references.append(descriptor(cv2.resize(f,(160,90),interpolation=cv2.INTER_AREA)))
        cap.release()
        data=[match_features(f,references) for f in frames(source,sampled/(video+'.avi') if sampled else None)]
        if abs(len(data)-length)>1:raise ValueError(f'Incomplete broadcast {video}: {len(data)} vs {length:.2f}')
        inputs[video]=np.array(data)
        meta[video]=dict(duration_seconds=round(length,2),sampled_seconds=len(data),template_source_frames=exemplars,source_fps=fps,
                         rally_seconds=sorted(set(int(t) for a,b in rally_ranges for t in range(int(np.ceil(a/fps)),int(np.floor(b/fps))))))
    review=[];counts=defaultdict(int)
    with gz_writer(out/'broadcast-camera-seconds.csv.gz',['video','second','high_court_score','high_court_view']) as writer:
        for video in VIDEOS:
            train=[(inputs[v][i],y) for v in VIDEOS if v!=video for i,y in labels[v].items()]
            x,y=zip(*train)
            model=make_pipeline(StandardScaler(),LogisticRegression(C=1,random_state=714,max_iter=1000))
            model.fit(x,y)
            prob=model.predict_proba(inputs[video])[:,1];pred=prob>=.5
            cm=defaultdict(int)
            for t,y in labels[video].items():
                k=('true_' if int(pred[t])==y else 'false_')+('positive' if pred[t] else 'negative')
                cm[k]+=1;counts[k]+=1;review.append(dict(video=video,second=t,review=y,score=round(float(prob[t]),6),prediction=int(pred[t])))
            during=meta[video].pop('rally_seconds')
            meta[video].update(predicted_high_view_seconds=int(pred.sum()),reference_rally_sampled_seconds=len(during),reference_rally_seconds_high_view=int(pred[during].sum()),review_confusion=cm)
            for t,p in enumerate(prob):writer.writerow(dict(video=video,second=t,high_court_score=round(float(p),5),high_court_view=int(pred[t])))
    dump(out/'broadcast-camera-audit.json',dict(unit='one sampled second',calibration='three reference views from the same broadcast',scope='main elevated centered end-court camera; replay and dead time can share this view',sample='48 uniformly sampled seconds per match; hand-reviewed before fitting; leave entire match out of classifier training',confusion=counts,matches=meta,review=review))
    print(dict(counts),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--sampled',type=Path)
    a=p.parse_args();build(a.cache,a.output,a.sampled)
