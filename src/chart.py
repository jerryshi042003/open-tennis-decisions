"""Extract decision situations from the six public Match Charting Project point files."""
import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from counts import CountBook
from common import DATA, dump, gz_writer, read_csv
from notation import ParseError, annotate_geometry, parse_point, _serve_court

FIELDS = 'match_id point shot player opponent situations type wing target path next_wing approach outcome point_won incoming_depth rally_depth_code direction_code prev_direction_code prev_type opponent_hand score serve_number sequence'.split()

def matches(source):
    meta = {}
    for tour in ('m','w'):
        for row in read_csv(source / f'charting-{tour}-matches.csv'):
            if row['Player 1'] in ('L','R') or not row['Player 1'] or not row['Player 2']:
                continue  # shifted duplicate metadata in upstream
            mid = row['match_id']
            info = dict(id=mid, tour=tour, date=mid.split('-')[0], event=row['Tournament'], surface=row['Surface'],
                        players=[row['Player 1'].strip(),row['Player 2'].strip()],
                        hands=[(row['Pl 1 hand'] or '').strip(),(row['Pl 2 hand'] or '').strip()],
                        charter=row['Charted by'] or '')
            if mid in meta and meta[mid]!=info:
                raise ValueError(f'Conflicting valid match metadata: {mid}')
            meta[mid]=info
    return meta

def target_lane(code, hand):
    if code=='2': return 'middle'
    if code not in ('1','3') or hand not in ('R','L'): return 'unknown'
    return 'forehand side' if (code=='1')==(hand=='R') else 'backhand side'

def played_role(sh):
    if sh.get('shot')=='drop-shot':return 'drop'
    if sh.get('stop_volley'):return 'drop_volley'
    return ''

def selected(shots):
    for i,sh in enumerate(shots[1:],1):
        prev=shots[i-1]
        roles=[]
        if sh.get('approach'):roles.append('approach')
        if played_role(sh):roles.append(played_role(sh))
        if played_role(prev)=='drop':roles.append('drop_reply')
        if prev.get('approach'):roles.append('approach_reply')
        if i==2 and prev.get('return_depth')=='in-service-boxes':
            roles.append('short_return')
            if sh.get('approach'):roles.append('short_return_approach')
        if roles: yield i,sh,prev,roles

def build(source, output=DATA):
    meta=matches(source); serve_counts=CountBook(); counts=Counter(); parse_fail=Counter(); examples={}
    # Compact row signatures identify duplicate point IDs; omit contradictory records on both copies.
    from hashlib import blake2b
    def signature(row):
        keys=('Set1','Set2','Gm1','Gm2','Pts','Svr','1st','2nd','PtWinner')
        return blake2b('\t'.join(row[k] or '' for k in keys).encode(),digest_size=12).digest()
    touched=set(); used=set(); catalog=set(); ambiguous=set()
    with gz_writer(output/'chart-decisions.csv.gz',FIELDS) as out:
        for f in sorted(source.glob('charting-?-points-*.csv')):
            seen={}
            for row in read_csv(f):
                key=row['match_id'],row['Pt']
                sig=signature(row)
                if key in seen and sig!=seen[key]:ambiguous.add(key)
                seen[key]=sig
            del seen
            used_here=set()
            for r in read_csv(f):
                counts['input_rows']+=1
                mid=r['match_id']; key=mid,r['Pt']
                if key in ambiguous:counts['conflicting_point_rows']+=1;continue
                if key in used_here:counts['duplicate_rows']+=1;continue
                used_here.add(key)
                if mid not in meta or r['Svr'] not in ('1','2') or r['PtWinner'] not in ('1','2'):
                    counts['missing_identity_or_winner']+=1;continue
                touched.add(mid)
                m=meta[mid]; serve_number=2 if (r['2nd'] or '').strip() else 1
                code=(r['2nd'] if serve_number==2 else r['1st']) or ''
                try: shots,_=parse_point(code,serve_number)
                except ParseError as e:
                    counts['undecoded_points']+=1;parse_fail[e.reason]+=1;examples.setdefault(e.reason,[mid,r['Pt'],code]);continue
                if not shots: counts['no_coded_shots']+=1;continue
                if any(s.get('terminal') for s in shots[:-1]):
                    counts['early_terminator']+=1;continue
                counts['parsed_points']+=1; counts['rally_contacts']+=len(shots)-1
                if shots[0].get('serve_in'):
                    server=int(r['Svr'])-1;won=int(r['Svr']==r['PtWinner'])
                    placement={'wide':'Wide','body':'Body','T':'T'}.get(shots[0].get('serve_placement'),'Unknown')
                    for situation in ('body_serve','first_serve' if serve_number==1 else 'second_serve'):
                        serve_counts.record(situation,mid,m['players'][server],placement,won)
                    if placement=='Body':
                        reply=shots[1] if len(shots)>1 else {}
                        wing={'forehand':'Forehand','backhand':'Backhand'}.get(reply.get('wing'),'Uncoded return wing' if reply else 'No coded return')
                        serve_counts.record('body_serve_reply',mid,m['players'][server],wing,won)
                if len(shots)<2:continue
                # The source point score can be server-relative or P1-relative; parity is invariant.
                tb= r['Pts'].split('-')
                numbered_tiebreak=len(tb)==2 and any(x not in ('0','15','30','40','AD','A') for x in tb)
                court=_serve_court(r['Pts'], numbered_tiebreak)
                annotate_geometry(shots,int(r['Svr']),court)
                for i,sh,prev,roles in selected(shots):
                    p=sh['striker_player']-1
                    c=sh.get('mcp_direction_code',''); following=shots[i+1] if i+1<len(shots) else {}
                    row=dict(match_id=mid,point=r['Pt'],shot=i+1,player=m['players'][p],opponent=m['players'][1-p],
                             situations='|'.join(roles),type=sh['mcp_shot_desc'],wing=sh.get('wing') or 'unknown',
                             target=target_lane(c,m['hands'][1-p]),path=sh['direction_ours'],next_wing=following.get('wing','') or '',
                             approach=int(bool(sh.get('approach'))),outcome=sh['outcome'],point_won=int(p+1==int(r['PtWinner'])),
                             incoming_depth=prev.get('return_depth',''),rally_depth_code=sh.get('depth_code_undocumented',''),
                             direction_code=c,prev_direction_code=prev.get('mcp_direction_code',''),prev_type=prev['shot'],
                             opponent_hand=m['hands'][1-p],score=r['Pts'],serve_number=serve_number,sequence=code)
                    out.writerow(row);used.add(mid);counts['output_rows']+=1
                counts['drops_without_coded_reply']+=int(played_role(shots[-1])=='drop')
            overlap=catalog.intersection(k[0] for k in used_here)
            if overlap: raise ValueError(f'Match occurs in multiple point files: {sorted(overlap)[:3]}')
            catalog.update(k[0] for k in used_here)
            print(f.name,counts['output_rows'],flush=True)
    counts.update(input_matches=len(catalog),eligible_matches=len(touched),decision_matches=len(used),
                  conflicting_point_ids=len(ambiguous))
    dump(output/'chart-audit.json',dict(counts=counts,parse_failures=parse_fail,examples=examples))
    dump(output/'matches.json',{k:meta[k] for k in sorted(touched)})
    serve_counts.write(output/'questions')
    return counts

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);parser.add_argument('--output',type=Path,default=DATA)
    a=parser.parse_args();print(build(a.source,a.output))
