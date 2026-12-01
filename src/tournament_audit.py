"""Cross-check volunteer chart categories against archived Grand Slam website point flags.

No approach, net-play or placement label is used to register a match. Require
the entire point-number, server and winner sequence to agree in source order.
"""
import argparse
import csv
import gzip
import json
import re
import time
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from chart import matches
from common import ascii_key,dump,read_csv
from notation import ParseError,parse_point

REV='8ac86f7c62889b5d5c4cfec4c6403edcb8c5d993'
REPO='Aneeshers/tennis-sackmann-archive'
BASE=f'https://huggingface.co/datasets/{REPO}/resolve/{REV}/slam_pointbypoint/'
EVENTS={'Australian Open':'ausopen','Roland Garros':'frenchopen','French Open':'frenchopen','Wimbledon':'wimbledon','US Open':'usopen'}
def get(url):
    for i in range(4):
        try:
            with urlopen(url,timeout=60) as req:return req.read()
        except OSError:
            if i==3:raise
            time.sleep(2**i)
def source_files(folder):
    folder.mkdir(parents=True,exist_ok=True)
    entries=json.loads(get(f'https://huggingface.co/api/datasets/{REPO}/tree/{REV}/slam_pointbypoint?limit=1000'))
    files=[e['path'].split('/')[-1] for e in entries if re.fullmatch(r'slam_pointbypoint/20\d\d-[a-z]+-(?:points|matches)\.csv',e['path'])]
    def one(name):
        p=folder/name
        if not p.exists():
            blob=get(BASE+name);assert b'match_id' in blob[:300],name;p.write_bytes(blob)
    with ThreadPoolExecutor(3) as pool:list(pool.map(one,files))
    return sorted(folder.glob('*-matches.csv'))

def build(root,output,limit=None):
    folder=root/'slam-archive';allfiles=source_files(folder);meta=matches(root/'mcp');lookup=defaultdict(list);audit=Counter()
    for mid,m in meta.items():
        if m['event'] in EVENTS:lookup[(mid[:4],EVENTS[m['event']],tuple(sorted(ascii_key(n) for n in m['players'])))].append(mid)
    games={};order={}
    for file in allfiles[:limit]:
        for m in read_csv(file):
            key=m['match_id'];parts=key.split('-')
            if len(parts)!=3:continue
            players=[m['player1'],m['player2']];idx=(parts[0],parts[1],tuple(sorted(ascii_key(n) for n in players)))
            choices=lookup.get(idx,[])
            if len(choices)!=1:continue
            chart=choices[0];games[key]=chart;order[key]=[next(j+1 for j,n in enumerate(meta[chart]['players']) if ascii_key(n)==ascii_key(v)) for v in players]
    needed=set(games.values());raw=defaultdict(dict);conflict=set()
    for file in sorted((root/'mcp').glob('charting-?-points-*.csv')):
        for r in read_csv(file):
            mid=r['match_id'];p=r['Pt']
            if mid not in needed or not p.isdigit() or r['Svr'] not in ('1','2') or r['PtWinner'] not in ('1','2'):continue
            val=(int(r['Svr']),int(r['PtWinner']),r['1st'] or '',r['2nd'] or '')
            i=int(p)
            if i in raw[mid] and raw[mid][i]!=val:conflict.add(mid)
            raw[mid][i]=val
    overall=defaultdict(Counter);tournaments={};example=defaultdict(list);matches_by_flag=Counter()
    for mf in allfiles[:limit]:
        event=mf.name.removesuffix('-matches.csv');file=mf.with_name(event+'-points.csv');pb=defaultdict(dict);bad=set()
        for r in read_csv(file):
            key=r['match_id']
            if key not in games:continue
            i=(r.get('PointNumber') or '').strip()
            if not i.isdigit() or r.get('PointWinner') not in ('1','2') or r.get('PointServer') not in ('1','2'):continue
            if int(i) in pb[key]:bad.add(key)
            pb[key][int(i)]=r
        per=defaultdict(Counter)
        for key,official in pb.items():
            mid=games[key];chart=raw[mid];flip=order[key];audit['pair_event_year']+=1
            if key in bad or mid in conflict:audit['conflicting_match']+=1;continue
            if chart.keys()!=official.keys():audit['incomplete_point_match']+=1;continue
            if any(chart[i][:2]!=(flip[int(r['PointServer'])-1],flip[int(r['PointWinner'])-1]) for i,r in official.items()):audit['server_or_winner_mismatch']+=1;continue
            audit['complete_matches']+=1
            has_net=any(r.get('P1NetPoint')=='1' or r.get('P2NetPoint')=='1' for r in official.values())
            if has_net:matches_by_flag['net']+=1
            if any((r.get('ServeWidth') or '').strip() in ('W','C','B') for r in official.values()):matches_by_flag['serve_width']+=1
            if any((r.get('ReturnDepth') or '').strip() in ('D','ND') for r in official.values()):matches_by_flag['return_depth']+=1
            for i,r in official.items():
                sv,w,first,second=chart[i]
                try:shots,_=parse_point(second or first,2 if second else 1)
                except ParseError:continue
                if not shots or any(s.get('terminal') for s in shots[:-1]):continue
                audit['decoded_points_in_aligned_matches']+=1
                sx=shots[0].get('serve_placement');ow=(r.get('ServeWidth') or '').strip()
                if sx in ('body','T','wide') and ow in ('B','BW','BC','W','C') and shots[0].get('serve_in'):
                    per['serve_width'][sx+'|'+ow]+=1
                if len(shots)>1 and (r.get('ReturnDepth') or '').strip() in ('D','ND'):
                    rp=shots[1].get('return_depth')
                    if rp:per['return_depth'][rp+'|'+r['ReturnDepth']]+=1
                if not has_net:continue
                for feed_player in (1,2):
                    p=flip[feed_player-1];flag=r.get(f'P{feed_player}NetPoint')
                    if flag not in ('0','1'):continue
                    hit=[s for j,s in enumerate(shots) if (sv if j%2==0 else 3-sv)==p]
                    marked=any(s.get('approach') or s.get('serve_and_volley') for s in hit)
                    volleys=any(s['shot'] in ('fh-volley','bh-volley','swing-volley','half-volley') for s in hit)
                    for measure,value in [('explicit_approach_or_serve_volley',marked),('marked_or_volley',marked or volleys)]:
                        per[measure][str(int(value))+'|'+flag]+=1
                    if flag=='1' and r.get(f'P{feed_player}NetPointWon') in ('0','1'):
                        per['net_win_consistency'][str(int(p==w))+'|'+r[f'P{feed_player}NetPointWon']]+=1
                    if marked!=(flag=='1') and len(example[event])<3:example[event].append([mid,i,meta[mid]['players'][p-1],int(marked),int(flag)])
        tournaments[event]=dict(per)
        for k,c in per.items():overall[k].update(c)
    dump(output/'tournament-audit.json',dict(revision=REV,source_files=len(allfiles[:limit]),alignment=audit,matches_with_recorded_signal=matches_by_flag,confusion=overall,by_event=tournaments,disagreements=example))
    print('coverage',dict(audit),dict(matches_by_flag),'net',overall['explicit_approach_or_serve_volley'])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--limit',type=int)
    a=p.parse_args();build(a.cache,a.output,a.limit)
