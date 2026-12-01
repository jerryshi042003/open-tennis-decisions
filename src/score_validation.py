"""Validate opportunity flags against the next observed pre-point scoreboard."""
import argparse
import csv
import gzip
from collections import Counter,defaultdict
from pathlib import Path
from common import DATA,dump,read_csv

def build(cache,out):
    with gzip.open(out/'score-context.csv.gz','rt') as f:
        scored={(r['match'],int(r['point'])):r for r in csv.DictReader(f)}
    ids={k[0] for k in scored};by=defaultdict(dict);issues=[];result=defaultdict(Counter)
    for file in sorted((cache/'mcp').glob('charting-?-points-*.csv')):
        for r in read_csv(file):
            if r['match_id'] in ids:by[r['match_id']][int(r['Pt'])]=[r['Svr'],r['PtWinner'],int(r['Set1'])+int(r['Set2']),int(r['Gm1'])+int(r['Gm2'])]
    for (mid,p),r in scored.items():
        points=by[mid];sv,win,s,g=points[p];role='S' if sv==win else 'R';nextpoint=points.get(p+1)
        set_won=r['set_point']==role
        if nextpoint:
            _,_,s2,g2=nextpoint;actual=s2>s
            result['set_on_next_scoreboard'][str(set_won==actual)]+=1
            if set_won!=actual:issues.append([mid,p,'set',set_won,actual])
            actual_break=role=='R' and r['tiebreak']=='0' and (actual or g2>g)
            flag=role=='R' and r['break_point']=='1'
            result['break_on_next_scoreboard'][str(flag==actual_break)]+=1
            if flag!=actual_break:issues.append([mid,p,'break',flag,actual_break])
        if nextpoint or p==max(points):
            last=p==max(points)
            flag=r['match_point']==role
            result['match_ends_after_point'][str(flag==last)]+=1
            if last:result['observed_last_points']['won_on_match_point' if flag else 'other_ending']+=1
            if flag!=last:issues.append([mid,p,'match ending',flag,last])
    dump(out/'score-transition-audit.json',dict(comparisons=result,disagreements=issues))
    print(dict(result))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--data',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.data)
