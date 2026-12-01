"""Link independently acquired video contact times to a tracked path for average horizontal pace."""
import argparse
import csv
import gzip
import math
from collections import Counter
from pathlib import Path
from common import DATA, dump, gz_writer
from counts import CountBook
from linkage import tracking_matches
from tracking import build as track_build

def build(root,work,out):
    with gzip.open(work/'video-xref.csv.gz','rt') as f:
        times={(r['match_id'],r['point'],r['shot']):r for r in csv.DictReader(f)}
    ids={mid for mid,_,_ in times};_,matchmap=tracking_matches(root)
    subset={k for k,v in matchmap.items() if v[0] in ids}
    track_build(root,work/'cross-track',only_matches=subset)
    counts=Counter();book=CountBook();example={};matched=set();vis=set()
    fields='match_id point shot video_id clip frame next_frame fps track_match point_id hitter receiver hit_height hit_depth hit_side out_depth out_side net_side angle mean_kph peak incoming_depth target_lane chart_type approach prev_approach prev_type won'.split()
    with gzip.open(work/'cross-track/tracking-shots.csv.gz','rt') as inp,gz_writer(work/'geometry-clocks.csv.gz',fields) as joined:
        for r in csv.DictReader(inp):
            k=(r['chart_match'],r['chart_point'],r['shot']);x=times.get(k)
            if not x:continue
            counts['paired_contacts']+=1;matched.add(k[0])
            if not x['next_frame'] or r['in_bounds']!='1' or r['ended_error']=='1':
                counts['no_observed_flight_to_reply']+=1;continue
            # The next opponent's impact must exist and match the next video event.
            # The cached row for that next hit carries its own coordinates in the opposite orientation.
            # Collected in a second compact pass below via per-match shot indexing.
    return compute_paces(work,out,times,counts,matched)

def compute_paces(work,out,times,counts,matched):
    fields='match_id point shot video_id clip frame next_frame fps track_match point_id hitter receiver hit_height hit_depth hit_side out_depth out_side net_side angle mean_kph peak incoming_depth target_lane chart_type approach prev_approach prev_type won'.split()
    book=CountBook();examples={};complete_matches=set();narrow=[];files=work/'cross-track'
    def store(previous,current,joined):
        r=previous
        if r['track_match']!=current['track_match'] or r['point_id']!=current['point_id'] or int(r['shot'])+1!=int(current['shot']):return
        key=(r['chart_match'],r['chart_point'],r['shot']);v=times.get(key)
        if not v or not v['next_frame'] or r['in_bounds']!='1' or r['ended_error']=='1':return
        t=(int(v['next_frame'])-int(v['frame']))/float(v['fps'])
        if not .15<t<4:counts['excluded_interval']+=1;return
        # In the hitter-facing coordinate system the current hit is at negative x, opposite hit at positive x.
        hx=-float(r['hit_depth']);hy=float(r['hit_side']);bx=float(r['out_depth']);by=float(r['out_side'])
        ox=float(current['hit_depth']);oy=-float(current['hit_side'])
        distance=math.hypot(bx-hx,by-hy)+math.hypot(ox-bx,oy-by)
        speed=3.6*distance/t
        if not 5<=speed<=180:counts['excluded_implausible_pace']+=1;return
        m=r['chart_match'];complete_matches.add(m)
        row=dict(match_id=m,point=r['chart_point'],shot=r['shot'],video_id=v['video_id'],clip=v['clip'],frame=v['frame'],next_frame=v['next_frame'],
                 fps=v['fps'],track_match=r['track_match'],point_id=r['point_id'],hitter=r['hitter'],receiver=r['receiver'],hit_height=r['hit_height'],
                 hit_depth=r['hit_depth'],hit_side=r['hit_side'],out_depth=r['out_depth'],out_side=r['out_side'],net_side=r['net_side'],
                 angle=r['path_angle'],mean_kph=round(speed,2),peak=r['peak'],incoming_depth=r['incoming_depth'],target_lane=r['target_lane'],
                 chart_type=r['chart_shot'],approach=r['chart_approach'],prev_approach=r['chart_prev_approach'],prev_type=r['chart_prev_type'],won=r['won'])
        joined.writerow(row);counts['timed_flights']+=1
        if r['row_kind']!='rally':return
        band='Under 60 km/h' if speed<60 else '60 to under 80 km/h' if speed<80 else '80 to under 100 km/h' if speed<100 else '100 km/h or more'
        for q in ['measured_pace']+(['approach_pace'] if r['chart_approach']=='1' else [])+(['drop_reply_pace'] if r['chart_prev_type']=='drop-shot' else []):
            book.record(q,m,r['hitter'],band,r['won']);examples.setdefault(q,{}).setdefault(band,[m,r['chart_point'],r['shot'],round(t,3),round(distance,2),round(speed,2),v['video_id'],int(v['frame'])/float(v['fps'])])
    with gzip.open(files/'tracking-shots.csv.gz','rt') as f,gz_writer(work/'geometry-clocks.csv.gz',fields) as joined:
        prev=None
        for current in csv.DictReader(f):
            if prev:store(prev,current,joined)
            prev=current
    book.write(out/'questions')
    counts.update(matches_with_paired_contacts=len(matched),matches_with_timed_flights=len(complete_matches))
    dump(out/'pace-audit.json',dict(counts=counts,examples=examples));print(dict(counts),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.cache,a.work,a.output)
