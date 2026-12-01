"""Map manually marked lead-shoe pixels onto independently fitted per-frame courts."""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np
import torch
from body_geometry import court, transform
from common import ROOT, DATA, dump

def build(cache,out):
    sys.path.insert(0,str((cache/'court-detector').resolve()))
    from tracknet import BallTrackerNet
    torch.set_num_threads(1);cv2.setNumThreads(1)
    model=BallTrackerNet(out_channels=15)
    model.load_state_dict(torch.load(cache/'court-weights.pt',map_location='cpu',weights_only=True));model.eval()
    groups=defaultdict(list)
    for row in csv.DictReader((ROOT/'annotations/shoe-pixels.csv').open()):groups[row['video']].append(row)
    result={}
    for video,marks in groups.items():
        cap=cv2.VideoCapture(str(cache/'video'/(video+'.mp4')));fps=cap.get(cv2.CAP_PROP_FPS);frames=[]
        for label in marks:
            frame=int(label['frame']);cap.set(cv2.CAP_PROP_POS_FRAMES,frame);ok,im=cap.read()
            if not ok:raise ValueError('Missing frame')
            fit=court(cv2.resize(im,(640,360)),model)
            if fit is None:raise ValueError('Camera fit failed')
            inv=np.linalg.inv(fit[0]);pt=np.array([float(label['x_px']),float(label['y_px'])])
            xy=transform(inv,[pt])[0]
            corners=transform(inv,[pt+[dx,dy] for dx in (-2,2) for dy in (-2,2)])
            jitter=np.abs(corners-xy).max(axis=0)
            frames.append(dict(frame=frame,source_second=round(frame/fps,3),world_xy_m=xy.round(4).tolist(),two_pixel_lateral_sensitivity_m=round(float(jitter[0]),3),two_pixel_depth_sensitivity_m=round(float(jitter[1]),3),withheld_line_error_px=fit[3]))
        cap.release();start,end=frames[0],frames[-1]
        result[video]=dict(point=marks[0]['point'],shot=marks[0]['shot'],hitter=marks[0]['hitter'],duration_s=round(end['source_second']-start['source_second'],3),lateral_displacement_m=round(abs(end['world_xy_m'][0]-start['world_xy_m'][0]),3),frames=frames)
    dump(out/'shoe-motion-audit.json',result)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.output)
