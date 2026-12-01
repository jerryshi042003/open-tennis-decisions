"""Attach score and serve context to each independently linked rally point."""
import argparse
import csv
import gzip
import json
from collections import Counter,defaultdict
from pathlib import Path
from common import DATA, dump, gz_writer, read_csv
from linkage import point_index, score_pair


def chances(pb,tour,event,server,chart_score):
    """Return S/R opportunity flags evaluated before this point is played."""
    s1,s2,g1,g2=chart_score
    games=[g1,g2] if server==1 else [g2,g1]
    sets=[s1,s2] if server==1 else [s2,s1]
    pts=[int(pb['server_score']),int(pb['returner_score'])]
    tiebreak=pb['is_tiebreak']=='1'
    target_sets=3 if tour=='m' else 2
    target_tb=10 if event=='australian_open' and sets==[target_sets-1,target_sets-1] else 7
    for i,role in enumerate(('S','R')):
        j=1-i
        if tiebreak:
            game=pts[i]+1>=target_tb and pts[i]+1-pts[j]>=2
            end_set=game
        else:
            game=pts[i]+1>=4 and pts[i]+1-pts[j]>=2
            end_set=game and games[i]+1>=6 and games[i]+1-games[j]>=2
        if game:return role,role if end_set else '',role if end_set and sets[i]+1>=target_sets else ''
    return '','',''


def build(root,out):
    tracks=json.loads((out/'tracking-matches.json').read_text());meta=json.loads((out/'matches.json').read_text())
    sought=defaultdict(set)
    with gzip.open(out/'position-book.csv.gz','rt') as f:
        for r in csv.DictReader(f):sought[r['match']].add(int(r['point']))
    idx=point_index(root/'mcp',set(sought),with_game_score=True);fields='match point score serve_number court_side tiebreak break_point set_point match_point opportunity'.split()
    counts=Counter();rows=[];compact={};conflicts=[]
    for mid,m in tracks.items():
        chart=m['chart_match']
        if chart not in sought:continue
        if m['event'] not in ('australian_open','roland_garros') or int(m['year']) not in (2019,2020,2021):raise ValueError('Review scoring rules for '+mid)
        names=m['players'];local={}
        for pb in read_csv(root/'tracking/play_by_play'/(mid+'_pbp.csv')):
            key=tuple(int(pb[k]) for k in ('set_num','game_num','point_num','serve_num'))
            entry=idx[chart].get(key)
            if not entry or entry[0] not in sought[chart]:continue
            pt,server,winner,score,_,game_score=entry
            if pb['server_id'] not in m['ids'] or pb['point_winner_id'] not in m['ids']:continue
            chartplayers=meta[chart]['players']
            if names[m['ids'].index(pb['server_id'])]!=chartplayers[server-1] or names[m['ids'].index(pb['point_winner_id'])]!=chartplayers[winner-1]:continue
            tb=pb['is_tiebreak']=='1'
            if score_pair(pb['server_score'],pb['returner_score'],tb)!=score.upper():continue
            gp,sp,mp=chances(pb,meta[chart]['tour'],m['event'],server,game_score)
            bp=int(gp=='R' and not tb)
            raw=pb['is_break_point'].strip().lower()
            if raw in ('true','false','0','1'):
                counts['source_breakpoint_agrees' if (raw in ('true','1'))==bool(bp) else 'source_breakpoint_differs']+=1
            side={'DeuceCourt':'deuce','AdCourt':'ad'}.get(pb['court_side'],'unknown')
            record=[score,key[3],side,int(tb),bp,sp,mp,gp]
            if pt in local and local[pt]!=record:conflicts.append((mid,pt))
            local[pt]=record
        if set(local)!=sought[chart]:raise ValueError(f'Source alignment missing in {mid}: {len(sought[chart]-set(local))} points')
        for pt,record in sorted(local.items()):
            rows.append(dict(zip(fields,[chart,pt,*record])))
            counts.update(points=1,break_points=record[4],set_points=int(bool(record[5])),match_points=int(bool(record[6])),tiebreak_points=record[3])
        compact[chart]=local
    if conflicts or len(compact)!=len(sought):raise ValueError('Mismatched match or duplicate keys')
    with gz_writer(out/'score-context.csv.gz',fields) as w:w.writerows(rows)
    (out/'score-context.json.gz').write_bytes(gzip.compress(json.dumps(compact,separators=(',',':')).encode(),mtime=0))
    dump(out/'score-context-audit.json',dict(matches=len(compact),counts=dict(counts),source='matched pre-point chart key, server, winner and score cross-checked with tracking play-by-play',role='S means server and R means receiver; empty means neither had this opportunity'))
    print(len(compact),counts)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--data',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.data)
