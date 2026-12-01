"""Predict contacts across fixed, untrimmed broadcast intervals, including cuts and replays."""
import argparse
import json
from pathlib import Path
import cv2
from common import dump
from video_model import infer,load_model

# Fixed intervals around published score-identified points, independent of detections.
# Every player in these intervals is right-handed.
WINDOWS=[('O2mLrGQ6tto',3058,3118),('i29zruv8mKc',5980,6040),('MG-RjlqyaJI',1915,1975)]
def build(cache,out,device,ids):
    model=load_model(cache,device);elements=(cache/'f3/data/f3set-tennis/elements.txt').read_text().splitlines()
    for yt,start,end in WINDOWS:
        if ids and yt not in ids:continue
        file=cache/'video'/(yt+'.mp4');cap=cv2.VideoCapture(str(file));fps=cap.get(cv2.CAP_PROP_FPS)
        if fps<=0:raise ValueError(f'Missing full source {yt}')
        lo=round(start*fps);hi=round(end*fps);pred=infer(dict(video=f'{yt}_{lo}_{hi}',near_hand='RH',far_hand='RH'),cap,model,elements);cap.release()
        hits=[dict(source_frame=lo+p['frame'],second=round((lo+p['frame'])/fps,3),label=p['label']) for p in pred]
        dump(out/(yt+'.json'),dict(video=yt,start=start,end=end,fps=fps,predictions=hits));print(yt,len(hits),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--device',default='cpu');p.add_argument('--ids',nargs='+')
    a=p.parse_args();build(a.cache,a.output,a.device,a.ids)
