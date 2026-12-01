"""Sensitivity, two-shot continuations, tactical conditions and measured example points."""
import argparse
import csv
import gzip
import hashlib
import itertools
from collections import Counter,defaultdict
from pathlib import Path
from common import DATA,dump
from counts import CountBook
from track_answers import target

FEATURES='hit_depth hit_side hit_height previous_hit_depth previous_hit_side incoming_depth incoming_side incoming_peak incoming_net'.split()
def value(r,key):
    return float(r[key]) if r.get(key) else None
def stable(r):
    return hashlib.sha256(('|'.join(r[k] for k in ['track_match','point_id','shot'])).encode()).hexdigest()
def fit_example(r):
    return int(hashlib.sha256(r['track_match'].encode()).hexdigest()[:10],16)%5==0
def build(cache,out):
    sens=defaultdict(lambda:[0,0,0]);counts=Counter();matches=Counter();book=CountBook()
    examples=[];cases={};allmatch=set();by_match=defaultdict(lambda:[0,0]);choices=defaultdict(list);hitter={}
    def include_case(r):
        mid=r['track_match'];score=stable(r)
        if not fit_example(r) or mid in cases and score>=cases[mid][0] or not r['chart_match']:return
        if not r['incoming_depth'] or r['in_bounds']!='1' or r['ended_error']=='1':return
        title=f"{r['hitter']} against {r['receiver']} · {r['event'].replace('_',' ').title()} {r['season']} · point {r['chart_point']}, shot {r['shot']}"
        where=r['target_lane'].replace('receiver-left','to the receiver’s left').replace('receiver-right','to the receiver’s right').replace('middle','in the middle')
        cases[mid]=(score,dict(title=title,features=[value(r,k) for k in FEATURES],actual=f"The ball landed {r['depth_band']}, {where}. {r['hitter']} {'won' if r['won']=='1' else 'lost'} the point.",source=[mid,r['point_id'],r['shot']],tour=r['tour']))
    def store(r,nxt):
        if r['row_kind']!='rally':return
        include_case(r)
        if r['chart_approach']!='1' or not r['incoming_depth']:return
        d=float(r['incoming_depth']);landed=r['in_bounds']=='1' and r['ended_error']=='0'
        mid=r['track_match'];label=target(r)
        for short,center,deep in itertools.product([5.9,6.4,6.9],[.30,.40,.50],[8.6425,9.1425,9.6425]):
            if d>short:continue
            tally=sens[(short,center,deep)];tally[0]+=1
            if landed and abs(float(r['out_side']))<=4.115*center and float(r['out_depth'])>=deep:
                tally[1]+=1;tally[2]+=int(r['won'])
        if d>6.4:return
        counts[label]+=1;by_match[mid][0]+=1;allmatch.add(mid)
        hit=r['hitter'];won=r['won'];hitter.setdefault(hit,[0,0]);hitter[hit][0]+=1
        if label=='Deep middle':
            matches[mid]+=1;by_match[mid][1]+=1;hitter[hit][1]+=1
            examples.append(dict(match=r['chart_match'],track=mid,point=r['chart_point'],point_id=r['point_id'],shot=r['shot'],hitter=hit,receiver=r['receiver'],won=int(won),incoming=[value(r,'incoming_side'),d],contact=[value(r,'hit_side'),value(r,'hit_depth')],landing=[value(r,'out_side'),value(r,'out_depth')],height=value(r,'hit_height'),next_wing=nxt['chart_wing'] if nxt else ''))
        prior_side=abs(float(r['previous_hit_side']));height=float(r['hit_height'])
        book.record('approach_opponent_wide' if prior_side>4.115 else 'approach_opponent_inside',mid,hit,label,won)
        book.record('short_approach_low' if height<=.65 else 'short_approach_high' if height>=1.4 else 'short_approach_waist',mid,hit,label,won)
        if nxt is None:
            follow='No further tracked contact'
        elif nxt['ended_error']=='1':
            follow='Reply was an error'
        elif nxt['chart_prev_approach']=='1' and nxt['chart_shot']=='lob':
            follow='Lob reply'
        else:
            follow='Other reply'
        book.record('short_approach_sequence',mid,hit,label+' → '+follow,won)
        if label=='Deep middle':book.record('deep_middle_next',mid,hit,follow,won)
        if nxt and nxt['hit_height']:book.record('short_approach_reply_height',mid,hit,'Under net height at contact' if float(nxt['hit_height'])<.914 else 'At or above net height',won)
    with gzip.open(cache/'tracking-shots.csv.gz','rt') as f:
        prev=None
        for r in csv.DictReader(f):
            same=prev and r['track_match']==prev['track_match'] and r['point_id']==prev['point_id'] and int(r['shot'])==int(prev['shot'])+1
            if prev:store(prev,r if same else None)
            prev=r
        if prev:store(prev,None)
    book.write(out/'questions')
    dump(out/'deep-middle-points.json',examples)
    dump(out/'strategy-audit.json',dict(short_approaches=sum(counts.values()),choices=counts,matches=len(allmatch),positive_matches=len(matches),positive_hitters=sum(v[1]>0 for v in hitter.values()),sensitivity=[dict(short=s,middle=c,deep=d,total=v[0],deep_middle=v[1],won=v[2]) for (s,c,d),v in sorted(sens.items())],
        by_hitter={h:v for h,v in hitter.items() if v[0]>=10},by_match=dict(by_match)))
    # Select 4 different held-out men's and 4 women's matches. No shot outcome determines inclusion.
    final=[]
    for tour in ('atp','wta'):
        pool=sorted((val for _,val in cases.values() if val['tour'].lower()==tour),key=lambda v:hashlib.sha256(v['source'][0].encode()).hexdigest())
        final.extend(pool[:4])
    if final:dump(out/'forecast-cases.json',[r for pair in itertools.zip_longest(final[:4],final[4:]) for r in pair if r])
    print('short approaches',sum(counts.values()),'deep-middle',len(examples),'held-out cases',len(final))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.output)
