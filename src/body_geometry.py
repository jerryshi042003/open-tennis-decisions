"""Test whether the incoming broadcast can supply the receiver's feet at hitter contact.

The published corridor measures lateral proximity to a projected ball path. It
does not assign intent. The joined paths, tagged contact frames and licensed
local video are inputs. See the study for calibration and selection limits.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
from collections import Counter,defaultdict
from pathlib import Path
import cv2
import numpy as np
import torch
from common import dump,gz_writer
from counts import CountBook

# TennisCourtDetector's 14 court keypoints, in its documented reference order.
KEYPTS=np.float32([[-5.485,11.885],[5.485,11.885],[-5.485,-11.885],[5.485,-11.885],
                  [-4.115,11.885],[-4.115,-11.885],[4.115,11.885],[4.115,-11.885],
                  [-4.115,6.40],[4.115,6.40],[-4.115,-6.40],[4.115,-6.40],[0,6.40],[0,-6.40]])
def transform(matrix,points):
    return cv2.perspectiveTransform(np.array(points,dtype=np.float32).reshape(-1,1,2),matrix).reshape(-1,2)

def paint_line(image,matrix,start,end):
    """Find the local white line along a projected boundary, robust to players crossing it."""
    a,b=transform(matrix,[start,end]);direction=b-a
    normal=np.array([-direction[1],direction[0]])/np.linalg.norm(direction)
    t=np.linspace(.07,.93,65);center=a[None,:]+t[:,None]*direction[None,:]
    offsets=np.arange(-15,16,dtype=float);grid=center[:,None,:]+normal[None,None,:]*offsets[None,:,None]
    coords=np.rint(grid).astype(int);x=np.clip(coords[:,:,0],0,639);y=np.clip(coords[:,:,1],0,359)
    # A painted line is lighter than the neighbouring court on both sides.
    brightness=image.min(axis=2).astype(float)[y,x]
    contrast=brightness[:,3:-3]-(brightness[:,:-6]+brightness[:,6:])/2
    top=contrast.argmax(axis=1);keep=contrast.max(axis=1)>20
    if keep.sum()<25:return None,None
    pts=grid[np.arange(len(grid)),top+3][keep].astype(np.float32)
    vx,vy,x0,y0=cv2.fitLine(pts,cv2.DIST_HUBER,0,.01,.01).ravel()
    line=np.array([-vy,vx,vy*x0-vx*y0])
    return line,float(np.median(np.abs(offsets[top[keep]+3])))

def refine_and_check(image,forward):
    lines=[]
    for a,b in [(0,1),(2,3),(0,2),(1,3)]:
        line,_=paint_line(image,forward,KEYPTS[a],KEYPTS[b])
        if line is None:return None
        lines.append(line)
    k=[]
    for h,v in [(0,2),(0,3),(1,2),(1,3)]:
        pt=np.cross(lines[h],lines[v])
        if abs(pt[2])<1e-5:return None
        k.append(pt[:2]/pt[2])
    refined=cv2.getPerspectiveTransform(KEYPTS[:4],np.float32(k))
    deltas=[]
    # These five inner lines were withheld from the boundary refinement.
    for a,b in [(4,5),(6,7),(8,9),(10,11),(12,13)]:
        _,delta=paint_line(image,refined,KEYPTS[a],KEYPTS[b])
        if delta is not None:deltas.append(delta)
    if len(deltas)<4 or np.median(deltas)>3.5:return None
    return refined,float(np.median(deltas))

def court(image,model):
    inp=torch.from_numpy(image.transpose(2,0,1).copy()).float()[None]/255
    with torch.inference_mode():maps=torch.sigmoid(model(inp))[0,:14].numpy()
    imagepts=[];world=[]
    for weights,coord in zip(maps,KEYPTS):
        # Reject a diffuse response or one without a confident local peak.
        _,peak,_,loc=cv2.minMaxLoc(weights)
        if peak<.70:continue
        x,y=loc;_,islands,_,centers=cv2.connectedComponentsWithStats((weights>.65).astype(np.uint8))
        island=islands[y,x]
        if island==0:continue
        imagepts.append(centers[island]);world.append(coord)
    if len(world)<7:return None
    # RANSAC threshold is in image pixels, so reprojection is fitted world->image.
    forward,mask=cv2.findHomography(np.float32(world),np.float32(imagepts),cv2.RANSAC,3.0)
    if forward is None or mask.sum()<7:return None
    used=mask.ravel().astype(bool);world=np.array(world)[used];img=np.array(imagepts)[used]
    if min(world[:,1])>=0 or max(world[:,1])<=0 or np.ptp(world[:,0])<7:return None
    err=np.linalg.norm(transform(forward,world)-img,axis=1)
        # Refine from outer paint and verify separate inner lines.
    result=refine_and_check(image,forward)
    if result is None:return None
    return result[0],int(used.sum()),float(np.median(err)),result[1]

def people(image,net):
    # YOLOv10 end-to-end ONNX returns x1,y1,x2,y2,confidence,COCO class in 640x640.
    pad=np.full((640,640,3),114,np.uint8);pad[140:500]=image
    net.setInput(cv2.dnn.blobFromImage(pad,1/255,(640,640),swapRB=True))
    candidates=[]
    for x1,y1,x2,y2,conf,cat in net.forward().reshape(-1,6):
        if int(cat)==0 and conf>=.16 and x2>x1 and y2-y1>=9:
            candidates.append(((float(x1+x2)*.5,float(y2)-140),float(conf),(int(x1),int(y1)-140,int(x2),int(y2)-140)))
    return candidates

def choose_people(image,net,matrix):
    chosen={}
    for foot,conf,rect in people(image,net):
        x,y=transform(np.linalg.inv(matrix),[foot])[0]
        if abs(x)>8.7 or abs(y)>17.2 or abs(y)<.35:continue
        # A stationary court-side official is usually outside the playing area.
        merit=conf-.14*max(0,abs(x)-4.115)-.07*max(0,abs(y)-14.2)
        near='near' if y<0 else 'far'
        if merit>chosen.get(near,(-9,))[0]:chosen[near]=(merit,float(x),float(y),rect,conf)
    return chosen

def build(cache,work,out,per,videoids):
    sys.path.insert(0,str((cache/'court-detector').resolve()))
    from tracknet import BallTrackerNet
    torch.set_num_threads(2);cv2.setNumThreads(1)
    model=BallTrackerNet(out_channels=15);model.load_state_dict(torch.load(cache/'court-weights.pt',map_location='cpu',weights_only=True));model.eval()
    net=cv2.dnn.readNetFromONNX(str(cache/'yolo10n.onnx'))
    annot={}
    for name in ('train','val','test'):
        for c in json.loads((cache/f'f3/data/f3set-tennis/{name}.json').read_text()):annot[c['video']]=c
    groups=defaultdict(list)
    with gzip.open(work/'geometry-clocks.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            if r['video_id'] in videoids and int(r['shot'])>=3 and r['net_side'] and float(r['out_depth'])>1:groups[r['video_id']].append(r)
    dest=work/'body-review-v2';dest.mkdir(exist_ok=True);results=[];counts=Counter()
    for vid,rows in sorted(groups.items()):
        cap=cv2.VideoCapture(str(cache/'video'/(vid+'.mp4')));fps=cap.get(cv2.CAP_PROP_FPS)
        if fps<1:continue
        byhash=sorted(rows,key=lambda r:hashlib.sha256((r['clip']+'|'+r['shot']).encode()).hexdigest())
        samples=[('hash sample',r) for r in byhash[:per]]
        # A separate enrichment set addresses the coaching situation; never combine it with natural frequency.
        present={(r['point'],r['shot']) for _,r in samples}
        samples.extend(('approach-enriched',r) for r in [r for r in byhash if r['approach']=='1' and (r['point'],r['shot']) not in present][:8])
        for ix,(selection,r) in enumerate(samples):
            name=vid+'_'+r['point']+'_'+r['shot'];prior=dest/(name+'.json')
            if prior.is_file():
                results.append(json.loads(prior.read_text()));continue
            row={k:r[k] for k in ('match_id','point','shot','video_id','clip','frame','fps','hitter','receiver','approach','won')};row.update(selection=selection,name=name,status='missing frame')
            cap.set(cv2.CAP_PROP_POS_FRAMES,int(r['frame']));ok,image=cap.read()
            if ok:
                image=cv2.resize(image,(640,360));cal=court(image,model)
                row['status']='court rejected'
                if cal:
                    matrix,used,err,line_error=cal;players=choose_people(image,net,matrix);c=annot[r['clip']]
                    hitter=c['events'][int(r['shot'])-1]['label'].split('_')[0];receiver='far' if hitter=='near' else 'near'
                    row.update(status='receiver undetected',hitter_camera=hitter,keypoints=used,reprojection_px=round(err,2),heldout_line_px=line_error)
                    for a,b in [(0,1),(1,3),(2,3),(0,2),(4,5),(6,7),(8,9),(10,11),(12,13)]:
                        a,b=transform(matrix,[KEYPTS[a],KEYPTS[b]]).round().astype(int);cv2.line(image,a,b,(80,215,50),1)
                    for side,(_,x,y,rect,conf) in players.items():
                        x1,y1,x2,y2=rect;color=(0,180,255) if side==receiver else (255,145,0);cv2.rectangle(image,(x1,y1),(x2,y2),color,1);cv2.circle(image,((x1+x2)//2,y2),3,color,-1)
                    if receiver in players:
                        _,x,y,rect,confidence=players[receiver]
                        # Receiver facing the camera has their right on screen-left.
                        sign=-1 if hitter=='near' else 1;receiver_side=x*sign;depth=abs(y)
                        flight=float(r['net_side'])+(float(r['out_side'])-float(r['net_side']))*depth/float(r['out_depth'])
                        row.update(screen_to_court=np.linalg.inv(matrix).tolist(),status='estimated',receiver_depth=round(depth,3),receiver_side=round(receiver_side,3),projected_side=round(flight,3),offset_m=round(abs(flight-receiver_side),3),person_conf=round(confidence,3),middle_bounce=int(r['target_lane']=='middle'))
                        if hitter in players:
                            row['hitter_screen_normalized']=round(players[hitter][1]*sign,3);row['hitter_tracking']=float(r['hit_side'])
                        spot=transform(matrix,[[flight*sign,y]])[0].round().astype(int);cv2.drawMarker(image,spot,(190,20,230),cv2.MARKER_CROSS,12,2)
                cv2.imwrite(str(dest/(name+'.jpg')),image)
            dump(prior,row);results.append(row)
        print(vid,len(samples),'review candidates',flush=True);cap.release()
    dump(work/'body-raw.json',results)
    summarize(work,out,results)
    print(Counter(r['status'] for r in results))
def summarize(work,out,rows):
    with gzip.open(work/'cross-track/tracking-shots.csv.gz','rt') as f:
        track={(r['chart_match'],r['chart_point'],int(r['shot'])):r for r in csv.DictReader(f) if r['chart_match']}
    audit=Counter();book=CountBook();review=[];diff=[];held=[];subsets=defaultdict(list);events=[]
    manual={r['source_key']:r for r in csv.DictReader((Path(__file__).resolve().parents[1]/'annotations/receiver-feet-review.csv').open())}
    for row in rows:
        audit[row['status']]+=1
        if row['status']!='estimated':continue
        mid,p,i=row['match_id'],row['point'],int(row['shot']);r=track[(mid,p,i)];nxt=track[(mid,p,i+1)]
        depth=row['receiver_depth'];bounce=float(r['out_depth']);side=float(r['out_side']);endx=float(nxt['hit_depth']);endy=-float(nxt['hit_side'])
        net=float(r['net_side']);pred_end=net+(side-net)*endx/bounce
        diff.append(abs(pred_end-endy));held.append(row['heldout_line_px'])
        # The line through net and bounce estimates initial direction. A second
        # construction lets the horizontal path change direction at the bounce.
        alt=row['projected_side'] if depth<=bounce or abs(endx-bounce)<.3 else side+(endy-side)*(depth-bounce)/(endx-bounce)
        row['two_segment_offset']=round(abs(alt-row['receiver_side']),3)
        if row['name'] in manual and 'screen_to_court' in row:
            ref=manual[row['name']];x,y=transform(np.array(row['screen_to_court']),[[float(ref['screen_x_640']),float(ref['screen_y_360'])]])[0];sign=-1 if row['hitter_camera']=='near' else 1
            review.append(dict(source_key=row['name'],lateral_abs_error_m=round(abs(row['receiver_side']-x*sign),3).item(),depth_abs_error_m=round(abs(row['receiver_depth']-abs(y)),3).item()))
        subs='body_corridor' if row['selection']=='hash sample' else 'body_approach_pilot'
        label='Within 0.75 m' if row['offset_m']<=.75 else 'More than 0.75 m away'
        book.record(subs,mid,row['hitter'],label,row['won']);subsets[subs].append(row)
        fields='match_id point shot video_id frame fps hitter receiver selection approach won offset_m two_segment_offset middle_bounce heldout_line_px'.split()
        events.append({k:row[k] for k in fields})
    book.write(out/'questions')
    with gz_writer(out/'body-corridors.csv.gz',fields) as w:w.writerows(events)
    def avg(values):return round(float(np.median(values)),3) if values else None
    summary={k:dict(n=len(v),within_at_threshold={t:sum(r['offset_m']<=t for r in v) for t in (.5,.75,1.)},middle_bounces=sum(r['middle_bounce'] for r in v),middle_and_corridor=sum(r['middle_bounce'] and r['offset_m']<=.75 for r in v),agreement_with_two_segment=sum((r['offset_m']<=.75)==(r['two_segment_offset']<=.75) for r in v)) for k,v in subsets.items()}
    dump(out/'body-audit.json',dict(eligible=dict(audit),samples=summary,manual_foot_checks=review,median_lateral_foot_difference_m=avg([r['lateral_abs_error_m'] for r in review]),median_depth_foot_difference_m=avg([r['depth_abs_error_m'] for r in review]),median_heldout_paint_error_px=avg(held),median_net_bounce_extrapolation_to_next_impact_error_m=avg(diff)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--per-match',type=int,default=16);p.add_argument('--ids',nargs='+',default=['i29zruv8mKc','AnWCIikbiO0','MG-RjlqyaJI','FY1DeATclio'])
    a=p.parse_args();build(a.cache,a.work,a.output,a.per_match,set(a.ids))
