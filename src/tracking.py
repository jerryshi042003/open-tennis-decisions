"""Measure incoming and outgoing ball geometry and independently cross-check chart labels.

The row-level intermediate is reconstructed locally from the upstream tracking repository.
Public products use aggregate measurements; the annotated MCP extract retains its own license.
"""
import argparse
import math
from collections import Counter, defaultdict
from pathlib import Path
from common import DATA, dump, gz_writer, read_csv
from linkage import chart_for_point, point_index, tracking_matches

BASELINE=11.885
SERVICE=6.40
SIDELINE=4.115
MIDDLE=SIDELINE*.40
DEEP=(BASELINE+SERVICE)/2
FIELDS='track_match chart_match point_id chart_point shot tour event season hitter_id hitter receiver opponent_hand won hit_depth hit_side hit_height previous_hit_depth previous_hit_side incoming_depth incoming_side incoming_peak incoming_net out_depth out_side peak net_height net_side path_angle target_lane depth_band baseline_lane ended_error in_bounds last_spin row_kind chart_approach chart_shot chart_code chart_depth chart_prev_type chart_prev_approach chart_wing rebound_height rebound_travel incoming_rebound_height'.split()

def number(v):
    try:
        n=float(v)
        return n if math.isfinite(n) else None
    except (ValueError,TypeError):return None

def depth_band(depth):
    if depth<=SERVICE:return 'short'
    if depth<DEEP:return 'mid-depth'
    return 'deep'

def lane(side):
    return 'middle' if abs(side)<=MIDDLE else 'receiver-right' if side>0 else 'receiver-left'

def positions(file):
    """One actual hit per strike, preserving source order to separate pre-/post-bounce apex."""
    deliveries=defaultdict(lambda:defaultdict(list))
    for r in read_csv(file):
        try:i=int(r['strike_index'])
        except (ValueError,TypeError):continue
        xyz=tuple(number(r[k]) for k in ('x','y','z'))
        if None not in xyz: deliveries[r['point_ID']][i].append((r['position'],xyz))
    return deliveries

def landmarks(events):
    hits=[xyz for label,xyz in events if label=='hit']
    if len(hits)!=1:return None
    ball={'hit':hits[0]}
    for label,xyz in events:
        if label=='bounce':
            ball.setdefault('bounce',xyz)
        elif label=='peak' and 'bounce' in ball:ball.setdefault('rebound_peak',xyz)
        elif label in ('net','peak') and 'bounce' not in ball:ball.setdefault(label,xyz)
    return ball

def eligible_bounce(bounce,sign):
    return bool(bounce and 0 < bounce[0]*sign <= BASELINE and abs(bounce[1])<=SIDELINE)

def build(root, output, limit=None, match=None, only_matches=None):
    track=root/'tracking';mcp,matchmap=tracking_matches(root)
    lookup=point_index(root/'mcp',{v[0] for k,v in matchmap.items() if (not match or match==k) and (only_matches is None or k in only_matches)})
    hands={r['id']:r['player_handedness'] for r in read_csv(track/'misc/player_ids.csv')}
    audit=Counter(); joined=Counter();covered=set();joined_m=set()
    cm=defaultdict(Counter);code_by_charter=defaultdict(Counter);catalog={}
    mismatch=defaultdict(list)
    rows=[r for r in read_csv(track/'misc/catalogue_all_matches_available.csv') if 'singles' in r['match_type'].lower()]
    with gz_writer(output/'tracking-shots.csv.gz',FIELDS) as out:
        for label in sorted((r for r in rows if (not match or r['match_id']==match) and (only_matches is None or r['match_id'] in only_matches)),key=lambda r:r['match_id'])[:limit]:
            mid=label['match_id'];ids=[label['player1_id'],label['player2_id']];names=[label['player1'],label['player2']]
            chartmid,mapping=matchmap.get(mid,('',{}))
            if chartmid:names=[mcp[chartmid]['players'][mapping[i]-1] for i in ids]
            catalog[mid]=dict(players=names,ids=ids,year=label['year'],event=label['tournament'],tour=label['league'],chart_match=chartmid)
            seqs=positions(track/'ball_trajectory'/(mid+'_ball_trajectory.csv'))
            points={};dupes=set()
            for pb in read_csv(track/'play_by_play'/(mid+'_pbp.csv')):
                key=pb['point_ID']
                if key in points:dupes.add(key)
                points[key]=pb
            for key,strikes in seqs.items():
                audit['trajectory_deliveries']+=1
                if key in dupes or key not in points:audit['nonunique_point_metadata']+=1;continue
                pb=points[key]
                if pb['point_end_type'] in ('Faulty Serve','DoubleFault') or pb['is_fault']=='1':
                    audit['fault_deliveries']+=1;continue
                if pb['server_id'] not in ids or pb['returner_id'] not in ids or pb['point_winner_id'] not in ids:
                    audit['missing_identity_or_winner']+=1;continue
                balls={k:landmarks(v) for k,v in strikes.items()}
                if not balls or not all(balls.values()):audit['ambiguous_strikes']+=1;continue
                if sorted(balls)!=list(range(1,max(balls)+1)):
                    audit['nonconsecutive_strikes']+=1;continue
                ck=chart_for_point(lookup.get(chartmid,{}),mapping,pb,strikes,joined) if chartmid else None
                if ck:joined_m.add(mid)
                for i in range(2,len(balls)+1):
                    b,prev=balls[i],balls[i-1];h=b['hit'];ph=prev['hit'];sign=1 if h[0]<0 else -1
                    if h[0]*ph[0]>=0:audit['nonalternating_hit']+=1;continue
                    if not (0<h[2]<5 and abs(h[0])<25 and abs(h[1])<15):
                        audit['implausible_hit']+=1;continue
                    ply=ids.index(pb['server_id'] if i%2==1 else pb['returner_id'])
                    outcome=pb['point_end_type'];terminal=i==len(balls)
                    chartsh=ck[1][i-1] if ck else {};prevchart=ck[1][i-2] if ck else {}
                    # An unmatched tracking sequence can end on the preceding player's last good shot.
                    # Only attribute an error to a hitter if that hitter lost the point.
                    error=terminal and outcome in ('Unforced Error','Forced Error') and pb['point_winner_id']!=ids[ply]
                    if ck and chartsh.get('forced') is not None:error=True
                    bounce=b.get('bounce');ib=prev.get('bounce')
                    inbound=eligible_bounce(bounce,sign)
                    incoming_in=eligible_bounce(ib,-sign)
                    net=b.get('net');peak=b.get('peak');innet=prev.get('net');inpeak=prev.get('peak')
                    dx=bounce[0]*sign if bounce else None;dy=bounce[1]*sign if bounce else None
                    projected=None
                    if inbound and net and abs(bounce[0]-net[0])>0.25:
                        projected=sign*(net[1]+(bounce[1]-net[1])*(sign*BASELINE-net[0])/(bounce[0]-net[0]))
                    srow=dict(track_match=mid,chart_match=chartmid if ck else '',point_id=key,chart_point=ck[0] if ck else '',
                              shot=i,tour=label['league'],event=label['tournament'],season=label['year'],hitter_id=ids[ply],
                              hitter=names[ply],receiver=names[1-ply],opponent_hand=hands.get(ids[1-ply],''),
                              won=int(ids[ply]==pb['point_winner_id']),hit_depth=abs(h[0]),hit_side=h[1]*sign,hit_height=h[2],
                              previous_hit_depth=abs(ph[0]),previous_hit_side=ph[1]*sign,
                              incoming_depth=abs(ib[0]) if incoming_in else '',incoming_side=ib[1]*sign if incoming_in else '',
                              incoming_peak=inpeak[2] if inpeak else '',incoming_net=innet[2] if innet else '',
                              out_depth=dx,out_side=dy,peak=peak[2] if peak else '',net_height=net[2] if net else '',
                              net_side=net[1]*sign if net else '',path_angle=round(math.degrees(math.atan2(abs(dy-h[1]*sign),dx+abs(h[0]))),2) if inbound else '',
                              target_lane=lane(dy) if inbound else '',depth_band=depth_band(dx) if inbound else '',
                              baseline_lane=lane(projected) if projected is not None else '',ended_error=int(error),
                              in_bounds=int(inbound),last_spin=number(pb['spin_rpm']) if terminal else '',
                              row_kind='return' if i==2 else 'rally',chart_approach=int(bool(chartsh.get('approach'))) if ck else '',
                              chart_shot=chartsh.get('shot',''),chart_code=chartsh.get('mcp_direction_code',''),
                              chart_depth=(chartsh.get('return_depth') if i==2 else chartsh.get('depth_code_undocumented')) or '',
                              chart_prev_type=prevchart.get('shot',''),chart_prev_approach=int(bool(prevchart.get('approach'))) if ck else '',
                              chart_wing=chartsh.get('wing',''),rebound_height=b['rebound_peak'][2] if b.get('rebound_peak') and inbound else '',
                              rebound_travel=math.dist(b['rebound_peak'][:2],bounce[:2]) if b.get('rebound_peak') and inbound else '',
                              incoming_rebound_height=prev['rebound_peak'][2] if prev.get('rebound_peak') and incoming_in else '')
                    out.writerow(srow);audit['shot_rows']+=1;covered.add(mid)
                    if not ck:continue
                    audit['aligned_strokes']+=1
                    if inbound and not error:
                        code=srow['chart_code'];want={'1':'receiver-right','2':'middle','3':'receiver-left'}.get(code)
                        if want:
                            cm['bounce vs chart'][want+'|'+srow['target_lane']]+=1
                            if projected is not None:cm['baseline projection vs chart'][want+'|'+lane(projected)]+=1
                        depth=srow['chart_depth']
                        expect={'7':'short','8':'mid-depth','9':'deep','in-service-boxes':'short','behind-service-line-shallow':'mid-depth','near-baseline':'deep'}.get(depth)
                        if expect:
                            group='documented return' if i==2 else 'optional rally digit'
                            cm[group][expect+'|'+srow['depth_band']]+=1
                            if i>2:
                                charter=mcp[chartmid]['charter']
                                code_by_charter[charter]['compared']+=1
                                code_by_charter[charter]['agree']+=int(expect==srow['depth_band'])
                    if ck and chartsh.get('outcome')=='winner' and error and len(mismatch['winner_error'])<5:
                        mismatch['winner_error'].append([mid,key,i])
    audit.update(catalog_matches=len(rows),covered_matches=len(covered),matched_catalogues=len(matchmap),aligned_matches=len(joined_m))
    dump(output/'tracking-audit.json',dict(counts=audit,point_alignment=joined,agreement=cm,rally_depth_by_charter=code_by_charter,exceptions=mismatch))
    dump(output/'tracking-catalogue.json',catalog)
    print(dict(audit),dict(joined),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--limit',type=int);p.add_argument('--match')
    a=p.parse_args();build(a.cache,a.output,a.limit,a.match)
