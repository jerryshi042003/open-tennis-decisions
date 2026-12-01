"""Run the published F3ED model on a full public broadcast, including dead time.

Process independent time blocks with overlapping context. A block owns events
whose source frame lies in its half-open interior. Checkpoints support resuming.
The differential audit uses only frames with a reference rally annotation.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import cv2
from common import dump,gz_writer
from video_model import load_model,infer
from video_eval import score,summarize

def build(cache,yt,work,out,device,start,limit):
    cap=cv2.VideoCapture(str(cache/'video'/(yt+'.mp4')));fps=cap.get(cv2.CAP_PROP_FPS);n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if fps<=0:raise ValueError('No full movie at '+str(cache/'video'/(yt+'.mp4')))
    folder=cache/'f3/data/f3set-tennis';elements=(folder/'elements.txt').read_text().splitlines()
    catalog=list(csv.DictReader((folder/'videos.csv').open()));source=[r for r in catalog if r['yt_id'].split('&')[0]==yt]
    if len(source)!=1:raise ValueError('Need a unique F3 source')
    match=source[0]['video_name'];refs=[]
    for split in ('train','val','test'):
        for r in json.loads((folder/(split+'.json')).read_text()):
            if r['video'].rsplit('_',2)[0]==match:refs.append((split,r))
    # Only run all-right-handed test matches; a switch of ends does not affect handedness.
    assert refs and all(split=='test' and r['near_hand']==r['far_hand']=='RH' for split,r in refs)
    pad=100;block=round(30*fps)//2*2;starts=list(range(0,n,block));work.mkdir(exist_ok=True,parents=True)
    model=None
    for j,lo in enumerate(starts):
        if j<start or limit is not None and j>=start+limit:continue
        hi=min(n,lo+block);file=work/(str(j)+'.json')
        if file.exists():continue
        if model is None:model=load_model(cache,device)
        first=max(0,lo-pad);end=min(n,hi+pad)
        pred=infer(dict(video=f'block_{first}_{end}',near_hand='RH',far_hand='RH'),cap,model,elements)
        accepted=[dict(frame=first+p['frame'],label=p['label']) for p in pred if lo<=first+p['frame']<hi]
        dump(file,dict(block=j,start=lo,end=hi,predicted=accepted));print(yt,j+1,'/',len(starts),len(accepted),flush=True)
    cap.release()
    completed={int(file.stem):json.loads(file.read_text()) for file in work.glob('*.json') if file.stem.isdigit()}
    if len(completed)!=len(starts):
        print('awaiting',len(starts)-len(completed),'blocks');return
    pred=[r for j in range(len(starts)) for r in completed[j]['predicted']];stats=Counter();intervals=[];clipframes=0
    for split,c in refs:
        _,lo,hi=c['video'].rsplit('_',2);lo=int(lo);hi=int(hi);intervals.append((lo,hi));clipframes+=hi-lo
        aligned=[dict(frame=p['frame']-lo,label=p['label']) for p in pred if lo<=p['frame']<hi]
        score(stats,c['events'],aligned,int(fps*.16+1e-8))
    annotated=sum(any(lo<=p['frame']<hi for lo,hi in intervals) for p in pred)
    chk=dict(video_id=yt,match=match,source_fps=fps,source_frames=n,duration_seconds=n/fps,blocks=len(starts),detections_total=len(pred),reference_clips=len(refs),reference_clip_total_seconds=clipframes/fps,detections_in_reference_clips=annotated,detections_outside_reference_clips=len(pred)-annotated,reference_scoring=summarize(stats),overlap_frames=pad)
    dump(out/(yt+'-audit.json'),chk)
    with gz_writer(out/(yt+'-events.csv.gz'),['source_frame','seconds','predicted_label','in_reference_clip']) as w:
        for p in pred:w.writerow(dict(source_frame=p['frame'],seconds=round(p['frame']/fps,3),predicted_label=p['label'],in_reference_clip=int(any(lo<=p['frame']<hi for lo,hi in intervals))))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('yt');p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--device',default='cpu');p.add_argument('--start',type=int,default=0);p.add_argument('--limit',type=int)
    a=p.parse_args();build(a.cache,a.yt,a.work,a.output,a.device,a.start,a.limit)
