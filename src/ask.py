"""Query the published position book offline with Python's standard library."""
import argparse
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from common import DATA

SITUATIONS={
    'short-approach':{'incoming_depth':{'Service box'},'approach':{'1'}},
    'short-attack':{'incoming_depth':{'Service box'},'approach':{'1'},'contact_depth':{'Service box','Midcourt','Inside baseline'},'stroke':{'Groundstroke','Slice'},'opponent_depth':{'Inside baseline','Behind baseline'},'previous_approach':{'0'}},
    'drop-reply':{'previous_stroke':{'Drop shot'}},
    'wide-forehand':{'contact_side':{'Outside singles sideline'},'wing':{'Forehand'}},
    'all':{},
}

def query(data,situation,where,by,pressure,player):
    filters={k:set(v) for k,v in SITUATIONS[situation].items()}
    for item in where:
        key,sep,value=item.partition('=')
        if not sep:raise ValueError('Use --where FIELD=VALUE')
        if key in filters:filters[key]&={value}
        else:filters[key]={value}
    scores={}
    if pressure:
        with gzip.open(data/'score-context.csv.gz','rt') as f:
            for r in csv.DictReader(f):
                key=pressure.replace('-','_')
                scores[(r['match'],r['point'])]=r[key] in ('1','S','R')
    totals=defaultdict(lambda:[0,0,set()]);matches=set();hitters=set();n=0
    with gzip.open(data/'position-book.csv.gz','rt') as f:
        source=csv.DictReader(f)
        bad=({by}|set(filters))-set(source.fieldnames)
        if bad:raise ValueError('Unknown field '+', '.join(sorted(bad))+'. Available: '+', '.join(source.fieldnames))
        for row in source:
            if player and row['hitter'].casefold()!=player.casefold():continue
            if pressure and not scores.get((row['match'],row['point'])):continue
            if any(row[k] not in allowed for k,allowed in filters.items()):continue
            result=totals[row[by]];result[0]+=1;result[1]+=int(row['won']);result[2].add(row['match'])
            n+=1;matches.add(row['match']);hitters.add(row['hitter'])
    return dict(situation=situation,filters={k:sorted(v) for k,v in filters.items()},score_filter=pressure,player=player,group_by=by,
                observations=n,matches=len(matches),hitters=len(hitters),options=[dict(choice=k,n=v[0],share=round(v[0]/n,6),point_wins=v[1],matches=len(v[2])) for k,v in sorted(totals.items(),key=lambda kv:(-kv[1][0],kv[0]))])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('situation',choices=SITUATIONS);parser.add_argument('--where',action='append',default=[],metavar='FIELD=VALUE')
    parser.add_argument('--by',default='landing',help='Any position-book column, e.g. next_family or third_family')
    parser.add_argument('--score',choices=['break-point','set-point','match-point','tiebreak'])
    parser.add_argument('--player',help='Complete hitter name');parser.add_argument('--data',type=Path,default=DATA)
    p=parser.parse_args()
    try:print(json.dumps(query(p.data,p.situation,p.where,p.by,p.score,p.player),indent=2,ensure_ascii=False))
    except ValueError as e:parser.error(str(e))
