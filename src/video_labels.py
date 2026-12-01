"""Register the authors' broadcast annotations against MCP without using the evaluated shot labels to select points."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from chart import matches
from common import DATA, ascii_key, dump, gz_writer
from counts import CountBook
from linkage import point_index, score_pair
from notation import ParseError, annotate_geometry, parse_point, _serve_court

F3_PATH={'CC':'Crosscourt','DL':'Down the line','IO':'Inside-out','II':'Inside-in','DM':'Middle'}
F3_SHOTS={'gs':'Groundstroke','slice':'Slice or chip','drop':'Drop shot','lob':'Lob','volley':'Volley','smash':'Overhead'}
CHART_SHOTS={'forehand':'gs','backhand':'gs','fh-slice':'slice','bh-slice':'slice','drop-shot':'drop','lob':'lob','fh-volley':'volley','bh-volley':'volley','overhead':'smash'}
MAP_FIELDS='match_id point shot video_id video_match clip frame next_frame fps location'.split()

def match_video(key, sample, table):
    endplayers={ascii_key(sample['near_name']),ascii_key(sample['far_name'])}
    if key in table and endplayers==set(map(ascii_key,table[key]['players'])):return key
    date=datetime.strptime(key[:8],'%Y%m%d')
    found=[m for m,info in table.items() if m[:4]==key[:4] and abs((datetime.strptime(m[:8],'%Y%m%d')-date).days)<=5
           and set(map(ascii_key,info['players']))==endplayers]
    return found[0] if len(found)==1 else None

def make_keyed_points(index):
    out=defaultdict(list)
    for (sn,gn,_,serve),(pt,sv,pw,score,code) in index.items():
        try:s,_=parse_point(code,serve)
        except ParseError:continue
        if len(s)<2 or any(sh.get('terminal') for sh in s[:-1]):continue
        out[(sn,gn,sv,pw,score,len(s))].append((pt,s))
    return out

def build(root,work,output):
    folder=root/'f3/data/f3set-tennis';source={r['video_name']:r for r in csv.DictReader((folder/'videos.csv').open())}
    video_ids=Counter(r['yt_id'].split('&')[0] for r in source.values())
    chart=matches(root/'mcp'); clips=[];mapping={};seen=set();events_count=Counter()
    for split in ('train','val','test'):
        for c in json.loads((folder/(split+'.json')).read_text()):
            name=c['video'];match=name.rsplit('_',2)[0]
            if name in seen:raise ValueError('Duplicate video clip '+name)
            seen.add(name); clips.append((match,c,split));events_count[split]+=len(c['events'])
            if match not in mapping:mapping[match]=match_video(match,c,chart)
    idx=point_index(root/'mcp',{m for m in mapping.values() if m})
    keyed={mid:make_keyed_points(tab) for mid,tab in idx.items()}
    counts=Counter();confusion=defaultdict(Counter);matched=set();book=CountBook();meta={}
    proposals=defaultdict(list);mismatches=defaultdict(list);accepted=defaultdict(list)
    for match,c,split in clips:
        v=source.get(match,{});yid=v.get('yt_id','').split('&')[0];fps=float(v['fps']) if v else None;first=int(c['video'].rsplit('_',2)[1])
        if not v:counts['clips_without_source_video_mapping']+=1
        events=[(e['frame'],e['label'].split('_')) for e in c['events']]
        if any(len(z)!=8 for _,z in events):raise ValueError('Unexpected label')
        last=events[-1][1];winner=last[0] if last[7]=='winner' else ('far' if last[0]=='near' else 'near')
        meta[match]=dict(players=[c['near_name'],c['far_name']],tour=match.split('-')[1].lower(),
                         event=match.split('-')[2].replace('_',' '),date=match[:8],source=yid,unique_video=video_ids[yid]==1)
        for i,(frame,e) in enumerate(events):
            side,location,kind,wing,stroke,path,approach,end=e;player=c[side+'_name'];won=side==winner
            def add(k,choice):
                book.record(k,match,player,choice,won)
                if video_ids[yid]==1:
                    proposals[k].append(dict(match=match,player=player,choice=choice,video=yid,sec=round((first+frame)/fps,2),clip=c['video'],shot=i+1))
            if stroke=='drop':add('video_drop_direction',F3_PATH.get(path,'Unknown'))
            if i and events[i-1][1][4]=='drop' and events[i-1][1][0]!=side:
                add('video_drop_reply',F3_PATH.get(path,'Unknown'))
                add('video_drop_reply_type',F3_SHOTS.get(stroke,'Unknown'))
            if approach=='approach' and kind!='serve':add('video_approach',F3_PATH.get(path,'Unknown'))
        if len(events)<2:counts['serve_only_clip']+=1;continue
        mid=mapping.get(match)
        if not mid or mid not in keyed:counts['no_matching_chart']+=1;continue
        players=list(map(ascii_key,chart[mid]['players']))
        sv_side=events[0][1][0]
        if events[0][1][2]!='serve' or any(a[1][0]==b[1][0] for a,b in zip(events,events[1:])):
            counts['invalid_order']+=1;continue
        op='far' if sv_side=='near' else 'near'
        try:sv=players.index(ascii_key(c[sv_side+'_name']))+1;pw=players.index(ascii_key(c[winner+'_name']))+1
        except ValueError:counts['identity_drift']+=1;continue
        sn=c['near_set']+c['far_set']+1;gn=c['near_game']+c['far_game']+1
        tie=c['near_game']==c['far_game']==6
        score=score_pair(c[sv_side+'_point'],c[op+'_point'],tie)
        options=keyed[mid].get((sn,gn,sv,pw,score,len(events)),[])
        if len(options)!=1:counts['ambiguous_point' if options else 'no_agreeing_point']+=1;continue
        pt,shots=options[0];accepted[(mid,pt)].append((match,c,events,shots,sv,score,tie,pt,yid,fps,first))
    with gz_writer(work/'video-xref.csv.gz',MAP_FIELDS) as out:
        for (mid,pt),items in accepted.items():
            if len(items)!=1:counts['multiple_video_clips_for_chart_point']+=len(items);continue
            match,c,events,shots,sv,score,tie,pt,yid,fps,first=items[0];counts['aligned_clips']+=1;matched.add(mid)
            annotate_geometry(shots,sv,_serve_court(score,tie))
            for i,((frame,e),s) in enumerate(zip(events,shots)):
                if video_ids[yid]==1:
                    out.writerow(dict(match_id=mid,point=pt,shot=i+1,video_id=yid,video_match=match,clip=c['video'],frame=first+frame,
                                      next_frame=first+events[i+1][0] if i+1<len(events) else '',fps=fps,location=e[1]))
                if not i:continue
                counts['aligned_nonserves']+=1
                pairs={'approach':('yes' if s.get('approach') else 'no','yes' if e[6]=='approach' else 'no'),
                       'wing':({'forehand':'fh','backhand':'bh'}.get(s.get('wing')),e[3]),
                       'stroke type':(CHART_SHOTS.get(s['shot']),e[4]),
                       'direction':(s['direction_ours'],{'CC':'crosscourt','IO':'crosscourt','II':'down-the-line','DL':'down-the-line','DM':'middle'}.get(e[5]))}
                for field,(a,b) in pairs.items():
                    if a in (None,'unknown') or b in (None,'-'):continue
                    confusion[field][a+'|'+b]+=1
                    if a!=b and len(mismatches[field])<8 and video_ids[yid]==1:
                        mismatches[field].append(dict(match=mid,point=pt,shot=i+1,chart=a,video_label=b,url=f'https://youtu.be/{yid}?t={max(0,int((first+frame)/fps)-3)}'))
    book.write(output/'questions')
    counts.update(clips=len(clips),matches=len(mapping),chart_matched_matches=len(matched),events=sum(events_count.values()))
    dump(output/'video-label-audit.json',dict(counts=counts,split_events=events_count,agreement=confusion,disagreements=mismatches,
                                             duplicate_source_ids={k:v for k,v in video_ids.items() if v>1}))
    dump(output/'video-matches.json',meta)
    # Keep a limited, diverse set of reference locators; the upstream annotation archive is linked separately.
    for k,rows in proposals.items():
        kept=[];bins=Counter()
        for r in sorted(rows,key=lambda r:hashlib.sha256((r['clip']+str(r['shot'])).encode()).hexdigest()):
            pair=(r['choice'],r['player'])
            if bins[pair]>=2:continue
            bins[pair]+=1;kept.append(r)
        proposals[k]=kept
    dump(output/'video-locators.json',proposals);print(dict(counts),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--output',type=Path,default=DATA);p.add_argument('--work',type=Path,required=True)
    a=p.parse_args();build(a.cache,a.work,a.output)
