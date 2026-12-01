"""Measure rebound shape, terminal spin coverage and public serve types/speed."""
import argparse
import csv
import gzip
import json
import math
import statistics
from collections import Counter,defaultdict
from pathlib import Path
from common import DATA,dump,read_csv
from counts import CountBook
from track_answers import target
from tracking import number

def build(root,derived,out):
    book=CountBook();coverage=defaultdict(Counter);peak=defaultdict(list);spin=defaultdict(list);speed=defaultdict(list)
    cat=json.loads((derived/'tracking-catalogue.json').read_text())
    names={i:n for r in cat.values() if r['chart_match'] for i,n in zip(r['ids'],r['players'])}
    for mid,m in cat.items():
        seen=set()
        for pb in read_csv(root/'tracking/play_by_play'/(mid+'_pbp.csv')):
            key=pb['point_ID']
            if key in seen:continue
            seen.add(key)
            if pb['is_fault']!='0' or pb['point_end_type'] in ('Faulty Serve','DoubleFault') or pb['server_id'] not in m['ids'] or pb['point_winner_id'] not in m['ids']:continue
            i=m['ids'].index(pb['server_id']);h=names.get(pb['server_id'],m['players'][i]);w=int(pb['server_id']==pb['point_winner_id'])
            k=pb['serve_type'];style=k if k in ('Slice','Kick','Flat','Pronated') else 'Unclassified or missing'
            book.record('tracked_serve_style',mid,h,style,w)
            if pb['serve_dir']=='Body':book.record('tracked_body_serve_style',mid,h,style,w)
            v=number((pb['serve_speed_kph'] or '').upper().replace('KPH','').strip())
            if v and 40<=v<=270:
                speed[m['tour']].append(v);label='Below 140 km/h' if v<140 else '140 to under 170 km/h' if v<170 else '170 to under 200 km/h' if v<200 else '200 km/h or more'
                book.record('tracked_serve_pace',mid,h,label,w)
    with gzip.open(derived/'tracking-shots.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            if r['row_kind']!='rally':continue
            mid=r['track_match'];player=names.get(r['hitter_id'],r['hitter']);won=int(r['won'])
            kind=r['chart_shot'];family='slice' if kind in ('fh-slice','bh-slice') else 'groundstroke' if kind in ('forehand','backhand') else 'other'
            if r['chart_match'] and r['last_spin'] and 0<float(r['last_spin'])<10000:
                spin[family].append(float(r['last_spin']))
            inn=number(r['incoming_rebound_height'])
            if inn is not None and 0<inn<6:
                if inn<=.65:book.record('low_rebound_reply',mid,player,target(r),won)
                if inn>=1.40:book.record('high_rebound_reply',mid,player,target(r),won)
            if r['in_bounds']!='1' or r['ended_error']=='1':continue
            cover=coverage[family];cover['in_court_landings']+=1
            h=number(r['rebound_height']);run=number(r['rebound_travel'])
            if h is None or run is None or not (0<h<8 and .01<=run<=30):continue
            cover['usable_rebound_peak']+=1
            group='Low, 0.65 m or less' if h<=.65 else 'High, at least 1.40 m' if h>=1.4 else 'Between 0.65 and 1.40 m'
            book.record('rebound_height',mid,player,group,won)
            if family in ('slice','groundstroke'):
                peak[family].append(h);book.record(family+'_rebound',mid,player,group,won)
            if r['chart_approach']=='1':book.record('approach_rebound',mid,player,group,won)
            angle=math.degrees(math.atan2(h,run))
            book.record('low_shallow_rebound',mid,player,'Low and shallow rise' if h<=.65 and angle<=20 else 'Other observed rise',won)
    book.write(out/'questions')
    def stats(x):return dict(n=len(x),median=round(statistics.median(x),3),q1=round(statistics.quantiles(x,n=4)[0],3),q3=round(statistics.quantiles(x,n=4)[2],3)) if len(x)>=2 else dict(n=len(x))
    dump(out/'rebound-audit.json',dict(coverage=coverage,rebound_height_m={k:stats(x) for k,x in peak.items()},last_spin_rpm={k:stats(x) for k,x in spin.items()},legal_serve_speed_kph={k:stats(x) for k,x in speed.items()}))
    print('peak coverage',dict(coverage),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('derived',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.derived,a.output)
