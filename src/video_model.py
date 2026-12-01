"""Score official F3Set test rallies from local copies of full broadcast files.

Usage: python src/video_model.py cache --output results --per-match 24
cache/f3 is the pinned F3Set checkout, cache/f3ed.pt is the authors' checkpoint,
and cache/video/VIDEO_ID.mp4 is the corresponding authorized full-length video.
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from common import dump

def decode(prob, elements):
    def best(lo,hi):return elements[lo+int(prob[lo:hi].argmax())]
    group=best(5,8)
    return '_'.join([best(0,2),best(2,5),group,best(8,10) if group!='serve' else '-',
                     best(10,16) if group!='serve' else '-',best(16,24),'approach' if prob[24]>.5 else '-',best(25,29)])

def extract_frames(capture, clip):
    import cv2
    import numpy as np
    _,first,last=clip['video'].rsplit('_',2)
    capture.set(cv2.CAP_PROP_POS_FRAMES,int(first))
    frames=[]
    for i in range(int(last)-int(first)):
        success,frame=capture.read()
        if not success:raise RuntimeError('Missing original frame in '+clip['video'])
        if i%2:continue
        h,w=frame.shape[:2];resized=cv2.resize(frame,(w*224//h,224))
        # Match the upstream extractor's JPEG round trip and centre crop.
        _,jpeg=cv2.imencode('.jpg',resized)
        decoded=cv2.imdecode(jpeg,cv2.IMREAD_COLOR);left=round((decoded.shape[1]-224)/2)
        frames.append(cv2.cvtColor(decoded[:,left:left+224],cv2.COLOR_BGR2RGB))
    return np.stack(frames)

def infer(clip,cap,model,elements):
    import numpy as np
    import torch
    from util.eval import non_maximum_suppression_np
    frames=extract_frames(cap,clip);n=len(frames)
    coarse=np.zeros((n,2));fine=np.zeros((n,len(elements)));support=np.zeros(n)
    hand=torch.tensor([[int(clip['far_hand']=='LH'),int(clip['near_hand']=='LH')]])
    mean=torch.tensor([.485,.456,.406]).view(1,3,1,1);std=torch.tensor([.229,.224,.225]).view(1,3,1,1)
    # Reference overlapping 96-step windows, stride 2 in source frames; the final
    # window also covers a partial tail when a clip ends on a window boundary.
    starts=list(range(-5,max(0,n-48),48))
    if not starts or starts[-1]+96<n:starts.append((starts[-1]+48) if starts else -5)
    for start in starts:
        left=max(0,start);right=min(n,start+96)
        valid=torch.from_numpy(frames[left:right]).permute(0,3,1,2).float()/255
        batch=torch.zeros((96,3,224,224))
        batch[left-start:right-start]=(valid-mean)/std
        _,a,b=model.predict(batch,hand,use_amp=False)
        coarse[left:right]+=a[0,left-start:right-start];fine[left:right]+=b[0,left-start:right-start];support[left:right]+=1
    assert (support>0).all()
    active=non_maximum_suppression_np(coarse/support[:,None],5).argmax(axis=1)
    return [dict(frame=2*int(i),label=decode(fine[i]/support[i],elements)) for i in np.flatnonzero(active)]

def load_model(cache,device):
    import cv2
    import torch
    import timm
    from unittest.mock import patch
    sys.path.insert(0,str((cache/'f3').resolve()))
    from train_f3set_f3ed import F3Set
    torch.set_num_threads(2);cv2.setNumThreads(1)
    factory=timm.create_model
    def blank_model(*args,**kwargs):
        kwargs['pretrained']=False
        return factory(*args,**kwargs)
    with patch.object(timm,'create_model',blank_model):
        model=F3Set(29,'rny002_tsm','gru',96,step=2,window=5,use_ctx=True,device=device)
    model._model._device=device  # upstream constructor leaves its context buffers on CUDA
    model.load(torch.load(cache/'f3ed.pt',map_location='cpu',weights_only=True))
    return model

def main(cache,out,limit,device,ids,rare=False):
    import cv2
    model=load_model(cache,device)
    folder=cache/'f3/data/f3set-tennis'
    videos={r['video_name']:r for r in csv.DictReader((folder/'videos.csv').open())}
    clips=json.loads((folder/'test.json').read_text())
    elements=(folder/'elements.txt').read_text().splitlines()
    for match,row in videos.items():
        yt=row['yt_id'].split('&')[0];file=cache/'video'/(yt+'.mp4')
        if not file.exists() or yt not in ids:continue
        here=[c for c in clips if c['video'].rsplit('_',2)[0]==match]
        if rare:
            here=[c for c in here if any(e['label'].split('_')[4]=='drop' or e['label'].split('_')[6]=='approach' for e in c['events'])]
        if not here:continue
        here=sorted(here,key=lambda c:hashlib.sha256(c['video'].encode()).hexdigest())[:limit]
        cap=cv2.VideoCapture(str(file));n=cap.get(cv2.CAP_PROP_FRAME_COUNT);fps=cap.get(cv2.CAP_PROP_FPS)
        if abs(fps-float(row['fps']))>.1:raise ValueError(f'Frame rate mismatch: {match} {fps}')
        out.mkdir(parents=True,exist_ok=True)
        for j,clip in enumerate(here):
            target=out/(clip['video']+'.json')
            if target.exists():continue
            pred=infer(clip,cap,model,elements)
            dump(target,dict(video=clip['video'],youtube=yt,source_fps=fps,source_frames=int(n),predicted=pred))
            print(yt,j+1,len(here),len(pred),'events',flush=True)
        cap.release()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--per-match',type=int,default=24);p.add_argument('--device',default='cpu');p.add_argument('--ids',nargs='+',default=['Lg2_-XjjvyY','MG-RjlqyaJI','9slLFh6h8a0'])
    p.add_argument('--rare',action='store_true',help='Restrict to clips with at least one human-labeled drop or approach for a separate sensitivity test')
    a=p.parse_args();main(a.cache,a.output,a.per_match,a.device,set(a.ids),a.rare)
