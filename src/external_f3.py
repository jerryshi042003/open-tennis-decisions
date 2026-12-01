"""Check F3ED on a second public action-spotting corpus. Clip selection uses IDs alone."""
import argparse
import csv
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path
import cv2
from broadcast_benchmark import BASE,REV,get
from common import dump,gz_writer
from video_model import infer,load_model
from video_eval import align

# OpenSportsLab source names and corresponding identities in F3Set. Only pairs of
# right-handed players qualify so neither a label nor inferred foot position is
# needed to supply the published checkpoint's near/far handedness inputs.
NAMES={
'wimbledon_2019_mens_final_djokovic_federer':('2019','Wimbledon','Djokovic','Federer'),
'usopen_2015_mens_final_federer_djokovic':('2015','US_Open','Federer','Djokovic'),
'usopen_2019_womens_final_andreescu_williams':('2019','US_Open','Andreescu','Williams'),
'wimbledon_2018_womens_quarterfinal_williams_giorgi':('2018','Wimbledon','Williams','Giorgi'),
'usopen_2019_womens_osaka_gauff':('2019','US_Open','Osaka','Gauff'),
'wimbledon_2019_womens_final_halep_williams':('2019','Wimbledon','Halep','Williams')}
WEIGHTS='https://drive.usercontent.google.com/download?id=1QM9FSHpZ0e6WWaNepUdIsORc56B4GPEK&export=download&confirm=t'
SHA='74539f80559615312aa3ad2631bfe96be4eff3f713dd05797340a9676c8711b8'

def build(cache,out,limit,match=None):
    cache.mkdir(exist_ok=True,parents=True);ann=cache/'external-test.json';get(BASE+'annotations-localization-test.json',ann)
    f3=cache/'f3/data/f3set-tennis';elements=(f3/'elements.txt').read_text().splitlines()
    membership=defaultdict(set)
    for split in ('train','val','test'):
        for c in json.loads((f3/(split+'.json')).read_text()):
            name=c['video'].rsplit('_',2)[0]
            for key,terms in NAMES.items():
                if all(term.lower() in name.lower() for term in terms) and ('-F-' in name if 'final_' in key and 'quarterfinal_' not in key else True):
                    membership[key].add(split)
    weights=cache/'f3ed.pt';get(WEIGHTS,weights)
    if hashlib.sha256(weights.read_bytes()).hexdigest()!=SHA:raise ValueError('Checkpoint digest mismatch')
    model=load_model(cache,'cpu')
    groups=defaultdict(list)
    for c in json.loads(ann.read_text())['data']:
        if c['metadata']['base_video'] in NAMES:groups[c['metadata']['base_video']].append(c)
    bymatch={};events=[];all_stats=Counter()
    for key,clips in sorted(groups.items()):
        if match is not None and key!=match:continue
        stats=Counter();chosen=sorted(clips,key=lambda c:hashlib.sha256(c['id'].encode()).hexdigest())[:limit]
        for c in chosen:
            path=cache/(c['metadata']['video']+'.mp4');get(BASE+c['inputs'][0]['path'],path)
            cap=cv2.VideoCapture(str(path));fps=cap.get(cv2.CAP_PROP_FPS);n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if fps<=0 or abs(n-c['metadata']['num_frames'])>3:raise ValueError(str(path))
            pred=infer({'video':f'clip_0_{n}','near_hand':'RH','far_hand':'RH'},cap,model,elements);cap.release()
            truth=[dict(frame=round(int(e['position_ms'])*fps/1000),side=e['label'].split('_')[0],role='serve' if 'serve' in e['label'] else 'swing',style=e.get('comment','') or '') for e in c['events'] if any(t in e['label'] for t in ('serve','swing'))]
            pair=align(truth,pred,int(.16*fps+1e-7));used=set()
            stats.update(clips=1,manual=len(truth),predicted=len(pred),timed=len(pair))
            for i,j in pair:
                a=truth[i];b=pred[j]['label'].split('_');used.add(j)
                stats['correct_side']+=int(b[0]==a['side'])
                stats['correct_serve_or_swing']+=int((b[2]=='serve')==(a['role']=='serve'))
                parts=a['style'].split('_')
                if len(parts)==2 and parts[0] in ('forehand','backhand'):
                    stats['known_wing']+=1;stats['correct_wing']+=int(b[3]==('fh' if parts[0]=='forehand' else 'bh'))
                    family={'topspin':'gs','slice':'slice','volley':'volley'}.get(parts[1]);stats['known_family']+=int(family is not None);stats['correct_family']+=int(family==b[4])
                    if parts[1]=='slice':stats['true_slice_matched']+=1;stats['correct_slice']+=int(b[4]=='slice')
                events.append([key,c['metadata']['video'],a['frame'],pred[j]['frame'],a['role'],a['style'],pred[j]['label']])
            stats['true_slices']+=sum(a['style'].endswith('_slice') for a in truth)
            stats['predicted_slices']+=sum(b['label'].split('_')[4]=='slice' for b in pred)
        bymatch[key]=dict(available_clips=len(clips),split_in_f3set=sorted(membership[key]),counts=dict(stats));all_stats.update(stats);print(key,dict(stats),flush=True)
    dump(out/'external-model-audit.json',dict(source_revision=REV,weights_sha256=SHA,tolerance_ms=160,per_match_limit=limit,total=all_stats,matches=bymatch))
    columns='match clip reference_frame model_frame manual_role manual_style predicted'.split()
    with gz_writer(out/'external-model-pairs.csv.gz',columns) as f:f.writerows(dict(zip(columns,row)) for row in events)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--per-match',type=int,default=12)
    p.add_argument('--match',choices=sorted(NAMES))
    a=p.parse_args();build(a.cache,a.output,a.per_match,a.match)
