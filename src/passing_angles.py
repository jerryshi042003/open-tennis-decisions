"""Describe the first passing reply after a landed short-ball approach.

Matched alternatives use only measurements made before the approaching player
struck the ball. A point's outcome and the opponent's reply never select its
comparison cases. All coordinates use metres in the striker's orientation.
"""
import argparse
import csv
import gzip
import itertools
import math
from collections import Counter
from pathlib import Path
from statistics import median
from common import dump,gz_writer
from track_answers import target

FEATURES=['hit_depth','hit_side','hit_height','incoming_depth','incoming_side','previous_hit_depth','previous_hit_side']
SCALES=[3.,2.,.5,2.,2.,3.,2.]
OUTSIDES={'Forehand side','Backhand side'}

def summarize(group):
    def med(key):
        vals=[r[key] for r in group if r[key] is not None];return dict(n=len(vals),median=round(median(vals),3) if vals else None)
    return dict(n=len(group),matches=len({r['match'] for r in group}),hitters=len({r['hitter'] for r in group}),point_wins=sum(r['won'] for r in group),reply_types=dict(Counter(r['reply_family'] for r in group)),
                reply_contact_distance_from_center_m=med('reply_from_center'),reply_contact_depth_m=med('reply_depth'),reply_contact_height_m=med('reply_height'),widest_baseline_corner_angle_degrees=med('corner_angle'),observed_landed_reply_angle_degrees=med('reply_angle'),next_hitter_displacement_from_approach_contact_m=med('next_hitter_displacement'))

def build(cache,out):
    rows=[]
    with gzip.open(cache/'tracking-shots.csv.gz','rt') as f:
        for _,gr in itertools.groupby(csv.DictReader(f),lambda r:(r['track_match'],r['point_id'])):
            p={int(r['shot']):r for r in gr}
            for i,r in p.items():
                if r['row_kind']!='rally' or r['chart_approach']!='1' or not r['incoming_depth'] or float(r['incoming_depth'])>6.4:continue
                dest=target(r)
                if dest not in OUTSIDES|{'Deep middle','Shorter middle'}:continue
                a=p.get(i+1);b=p.get(i+2) if a else None
                side=abs(float(a['hit_side'])) if a else None;depth=float(a['hit_depth']) if a else None
                xa=[float(r[k]) for k in FEATURES]
                # Following stroke has reversed its lateral convention. The
                # original hitter's third contact is back in the same frame.
                displacement=math.hypot(float(b['hit_depth'])-xa[0],float(b['hit_side'])-xa[1]) if b else None
                info=dict(match=r['chart_match'],point=int(r['chart_point']),shot=i,hitter=r['hitter'],tour=r['tour'],wing=r['chart_wing'],stroke=r['chart_shot'],previous=r['chart_prev_type'],destination=dest,won=int(r['won']),features=xa,
                       reply_family=a['chart_shot'] if a else 'no further contact',reply_from_center=side,reply_depth=depth,reply_height=float(a['hit_height']) if a else None,
                       corner_angle=math.degrees(math.atan2(4.115+side,11.885+depth)) if a else None,reply_angle=float(a['path_angle']) if a and a['in_bounds']=='1' and a['ended_error']=='0' and a['path_angle'] else None,next_hitter_displacement=displacement)
                rows.append(info)
    groups={dest:[r for r in rows if r['destination']==dest] for dest in sorted({r['destination'] for r in rows})}
    matched=[];ties=[];selector=[]
    for case in groups.get('Deep middle',[]):
        pool=[r for r in rows if r['destination'] in OUTSIDES and r['match']!=case['match'] and r['tour']==case['tour'] and r['wing']==case['wing'] and r['stroke']==case['stroke']]
        def distance(r):
            return math.sqrt(sum(((a-b)/s)**2 for a,b,s in zip(r['features'],case['features'],SCALES)) + (r['previous']!=case['previous']))
        pool.sort(key=lambda r:(distance(r),r['match'],r['point'],r['shot']))
        unique=set();controls=[]
        for r in pool:
            if r['match'] in unique:continue
            unique.add(r['match']);controls.append(r)
            if len(controls)==3:break
        if not controls:continue
        matched.append(case);ties.extend(controls)
        key=lambda r:[r['match'],r['point'],r['shot']]
        selector.append(dict(case=key(case),controls=[dict(key=key(r),distance=round(distance(r),4)) for r in controls]))
    audit=dict(groups={k:summarize(v) for k,v in groups.items()},matched_deep=summarize(matched),related_side_landings=summarize(ties),
               unique_control_shots=len({(r['match'],r['point'],r['shot']) for r in ties}),case_controls=selector,features=FEATURES,metre_scales=SCALES,
               matching='same tour, stroke and wing; other match; up to three nearest distinct matches; one distance penalty if previous stroke differs; controls can recur across cases',
               corner_angle='absolute angle between long axis and line from reply contact to farther opposite singles baseline corner; shorter and more acute targets remain possible')
    dump(out/'passing-angle-audit.json',audit)
    cols=['match','point','shot','hitter','destination','won','reply_family','reply_from_center','reply_depth','reply_height','corner_angle','reply_angle','next_hitter_displacement']
    with gz_writer(out/'passing-replies.csv.gz',cols) as w:
        for r in rows:w.writerow({k:round(r[k],4) if isinstance(r[k],float) else r[k] for k in cols})
    print({k:v['n'] for k,v in audit['groups'].items()},len(matched),len(ties))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('derived',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();build(a.derived,a.output)
