"""Build a categorical public position-and-reply book from match-linked observations.

The distributable rows contain derived bins and source keys. The code never
serializes the bulk tracking coordinates. Each continuation stays inside one
original point. Missing tracking indices stop a continuation.
"""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
from collections import Counter,defaultdict
from pathlib import Path
from common import DATA,dump,gz_writer
from track_answers import target,path

FIELDS='match point shot hitter wing stroke approach previous_stroke previous_approach incoming_depth contact_depth contact_side contact_height incoming_arc opponent_depth opponent_side landing direction next_family next_wing next_direction next_landing next_result third_family won'.split()
def family(s):
    return {'forehand':'Groundstroke','backhand':'Groundstroke','fh-slice':'Slice','bh-slice':'Slice','drop-shot':'Drop shot','lob':'Lob','fh-volley':'Volley','bh-volley':'Volley','swing-volley':'Swinging volley','half-volley':'Half-volley','overhead':'Smash','tweener':'Trick shot','serve':'Serve'}.get(s,'Unknown')
def depth(d):
    if not d:return 'Unobserved'
    d=float(d)
    return 'Service box' if d<=6.4 else 'Midcourt' if d<9.1425 else 'Inside baseline' if d<=11.885 else 'Behind baseline'
def side(x):
    d=abs(float(x))
    return 'Outside singles sideline' if d>=4.115 else 'Middle' if d<=1.646 else 'Inside sideline'
def reply(r):
    if r is None:return 'No further tracked contact'
    return 'Error' if r['ended_error']=='1' else 'Ball landed' if r['in_bounds']=='1' else 'No in-court bounce observed'
def build(cache,out):
    out.mkdir(exist_ok=True,parents=True);cols={k:{} for k in FIELDS if k not in ('point','shot','approach','previous_approach','won')}
    encoded=[];counts=Counter();book=defaultdict(lambda:[0,0]);ids=set()
    with gzip.open(cache/'tracking-shots.csv.gz','rt') as file,gz_writer(out/'position-book.csv.gz',FIELDS) as public:
        for _,point in itertools.groupby(csv.DictReader(file),lambda r:(r['track_match'],r['point_id'])):
            seq={int(r['shot']):r for r in point}
            for i,r in seq.items():
                if not r['chart_match'] or r['row_kind']!='rally':continue
                nxt=seq.get(i+1);third=seq.get(i+2) if nxt else None
                ids.add(r['chart_match']);h=float(r['hit_height']);apex=float(r['incoming_peak']) if r['incoming_peak'] else None
                row=dict(match=r['chart_match'],point=int(r['chart_point']),shot=i,hitter=r['hitter'],wing=(r['chart_wing'] or 'unknown').capitalize(),stroke=family(r['chart_shot']),approach=int(r['chart_approach']),
                    previous_stroke=family(r['chart_prev_type']),previous_approach=int(r['chart_prev_approach']),incoming_depth=depth(r['incoming_depth']),contact_depth=depth(r['hit_depth']),contact_side=side(r['hit_side']),
                    contact_height='Low' if h<=.65 else 'High' if h>=1.40 else 'Middle height',incoming_arc='Unobserved' if apex is None else 'At least 3 m' if apex>=3 else 'Below 3 m',
                    opponent_depth=depth(r['previous_hit_depth']),opponent_side=side(r['previous_hit_side']),landing=target(r),direction=path(r),
                    next_family=family(nxt['chart_shot']) if nxt else 'No further tracked contact',next_wing=(nxt['chart_wing'] or 'unknown').capitalize() if nxt else 'No further tracked contact',
                    next_direction=path(nxt) if nxt else 'No further tracked contact',next_landing=target(nxt) if nxt else 'No further tracked contact',next_result=reply(nxt),
                    third_family=family(third['chart_shot']) if third else 'No further tracked contact',won=int(r['won']))
                public.writerow(row);encoded.append([cols[k].setdefault(row[k],len(cols[k])) if k in cols else row[k] for k in FIELDS])
                counts['rows']+=1
                if row['approach'] and row['incoming_depth']=='Service box':
                    counts['short_approach']+=1
                    if row['landing']=='Deep middle':counts['short_deep_middle']+=1
                    if row['contact_depth']!='Behind baseline' and row['stroke'] in ('Groundstroke','Slice') and row['opponent_depth'] in ('Inside baseline','Behind baseline') and not row['previous_approach']:
                        counts['attacking_short_groundstroke']+=1
                        k=row['landing'];book[k][0]+=1;book[k][1]+=row['won']
    obj=dict(fields=FIELDS,dictionaries={k:list(v) for k,v in cols.items()},rows=encoded)
    (out/'position-book.json.gz').write_bytes(gzip.compress(json.dumps(obj,separators=(',',':'),ensure_ascii=False).encode(),compresslevel=7,mtime=0))
    dump(out/'position-book-audit.json',dict(counts=counts,matches=len(ids),attacking_short_groundstroke=book));print(dict(counts),len(ids))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.output)
