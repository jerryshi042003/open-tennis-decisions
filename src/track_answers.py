"""Aggregate observed landing choices by match. No bulk tracking coordinates are published."""
import argparse
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from common import DATA, dump
from counts import CountBook

def target(r):
    if r['ended_error']=='1':return 'Missed'
    if r['in_bounds']!='1':return 'No in-court landing recorded'
    if r['target_lane']=='middle':
        return 'Deep middle' if r['depth_band']=='deep' else 'Shorter middle'
    hand=r['opponent_hand']
    if hand not in ('left-handed','right-handed'):return 'Side with unknown handedness'
    return 'Forehand side' if (hand=='right-handed')==(r['target_lane']=='receiver-right') else 'Backhand side'

def path(r):
    if r['in_bounds']!='1' or r['ended_error']=='1':return target(r)
    if r['target_lane']=='middle':return 'Middle'
    a=float(r['hit_side']);b=float(r['out_side'])
    if abs(a)<=1.646:return 'From the middle to a side'
    return 'Crosscourt' if a*b<0 else 'Down the line'

def build(cache,output=DATA):
    book=CountBook();audit=defaultdict(int); examples={}
    cat=json.loads((cache/'tracking-catalogue.json').read_text())
    names={pid:name for row in cat.values() if row['chart_match'] for pid,name in zip(row['ids'],row['players'])}
    for row in cat.values():row['players']=[names.get(p,n) for p,n in zip(row['ids'],row['players'])]
    with gzip.open(cache/'tracking-shots.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            if r['row_kind']!='rally':continue
            mid=r['track_match'];player=names.get(r['hitter_id'],r['hitter']);won=int(r['won'])
            depth=float(r['incoming_depth']) if r['incoming_depth'] else None
            landing=target(r)
            def count(question,choice=landing):
                book.record(question,mid,player,choice,won)
                if r['chart_match'] and choice not in ('No in-court landing recorded','Missed'):
                    examples.setdefault(question,{}).setdefault(choice,[r['chart_match'],int(r['chart_point']),int(r['shot']),mid,r['point_id']])
            if depth is not None and depth<=6.4:
                count('short_ball')
                if r['chart_approach']=='1':count('short_approach')
                if r['chart_approach']!='':count('short_come_in','Marked approach' if r['chart_approach']=='1' else 'No approach marked')
            if r['chart_approach']=='1':count('measured_approach')
            if r['chart_prev_type']=='drop-shot':
                count('measured_drop_reply',path(r))
            if depth is not None and depth>=9.1425:count('deep_incoming')
            if abs(float(r['hit_side']))>=4.115:count('outside_sideline',path(r))
            if float(r['hit_height'])>=1.4:count('high_contact')
            if float(r['hit_height'])<=0.65:count('low_contact')
            if r['incoming_peak'] and float(r['incoming_peak'])>=3.0:count('high_arc_incoming')
            if float(r['previous_hit_depth'])<=6.4:count('opponent_last_at_net',path(r))
            if r['chart_approach']=='1' and r['peak'] and r['in_bounds']=='1' and r['ended_error']=='0':
                h=float(r['peak'])
                count('approach_arc','Below 2 m' if h<2 else '2 to under 3 m' if h<3 else '3 m or higher')
            if r['chart_approach']=='1' and r['path_angle'] and r['in_bounds']=='1' and r['ended_error']=='0':
                angle=float(r['path_angle'])
                count('approach_angle','Under 10°' if angle<10 else '10° to under 20°' if angle<20 else '20° or wider')
            if r['last_spin'] and r['chart_shot'] in ('forehand','backhand') and 0<float(r['last_spin'])<10000:
                rpm=float(r['last_spin'])
                count('final_spin','Under 1,500 rpm' if rpm<1500 else '1,500 to under 3,000 rpm' if rpm<3000 else '3,000 rpm or more')
    book.write(output/'questions')
    dump(output/'tracking-matches.json',cat);dump(output/'tracking-examples.json',examples)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.output)
