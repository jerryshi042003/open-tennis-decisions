"""Evaluate F3ED detections from broadcast pixels against held-out F3Set labels."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from common import dump, gz_writer

def align(truth, predicted, tolerance):
    """Maximize one-to-one matches in chronological order, then minimize timing error."""
    @lru_cache(maxsize=None)
    def best(i,j):
        if i == len(truth) or j == len(predicted):
            return (0,0,())
        candidates=[best(i+1,j),best(i,j+1)]
        delta=abs(truth[i]['frame']-predicted[j]['frame'])
        if delta<=tolerance:
            n,d,pairs=best(i+1,j+1)
            candidates.append((n+1,d-delta,((i,j),)+pairs))
        return max(candidates,key=lambda r:r[:2])
    return best(0,0)[2]

def score(stats, truth, preds, tolerance):
    pairs=align(truth,preds,tolerance)
    stats.update(truth=len(truth),predictions=len(preds),matched=len(pairs))
    for labels,which in ((truth,'true'),(preds,'pred')):
        for event in labels:
            cols=event['label'].split('_')
            for name,index,value in [('drop',4,'drop'),('approach',6,'approach'),('crosscourt',5,'CC')]:
                if cols[index]==value:stats[name+'_'+which]+=1
    for i,j in pairs:
        a,b=[e['label'].split('_') for e in (truth[i],preds[j])]
        stats['absolute_frame_error']+=abs(truth[i]['frame']-preds[j]['frame'])
        for k,name in enumerate(['side','lateral_position','role','wing','family','direction','approach','result']):
            if a[k]=='-' and k in (3,4):continue
            if k==5 and a[2]=='serve':continue
            stats[name+'_compared']+=1
            stats[name+'_correct']+=int(a[k]==b[k])
        for name,index,value in [('drop',4,'drop'),('approach',6,'approach'),('crosscourt',5,'CC')]:
            stats[name+'_true_positive']+=int(a[index]==b[index]==value)
    return pairs

def summarize(s):
    def ratio(a,b):return round(a/b,5) if b else None
    d=dict(s)
    for name in ['contacts','drop','approach','crosscourt']:
        tp,ref,pred=(s['matched'],s['truth'],s['predictions']) if name=='contacts' else (s[name+'_true_positive'],s[name+'_true'],s[name+'_pred'])
        d[name+'_metrics']=dict(true_positive=tp,reference=ref,predicted=pred,precision=ratio(tp,pred),recall=ratio(tp,ref),f1=ratio(2*tp,ref+pred))
    return d

def build(cache,pred_dir,out,limit):
    clips={r['video']:r for r in json.loads((cache/'f3/data/f3set-tennis/test.json').read_text())}
    available=defaultdict(list)
    for file in pred_dir.glob('*.json'):
        p=json.loads(file.read_text());available[p['youtube']].append(p)
    totals={ms:Counter() for ms in (80,100,160,240)}
    bymatch={};matches={};clipcount=0
    fields='youtube clip source_fps event reference_frame predicted_frame manual_label model_label'.split()
    with gz_writer(out/'pixel-events.csv.gz',fields) as rows:
        for yt,results in sorted(available.items()):
            counts=Counter()
            results=sorted(results,key=lambda p:hashlib.sha256(p['video'].encode()).hexdigest())[:limit]
            for p in results:
                c=clips[p['video']];t=c['events'];a=p['predicted'];fps=p['source_fps']
                # Quantize the tolerance conservatively in source frames.
                for ms,s in totals.items():score(s,t,a,int(fps*ms/1000+1e-8))
                pairing=score(counts,t,a,int(fps*.160+1e-8))
                forward=dict(pairing);paired=set(forward.values())
                for i,j in [(i,forward.get(i)) for i in range(len(t))]+[(None,j) for j in range(len(a)) if j not in paired]:
                    rows.writerow(dict(youtube=yt,clip=p['video'],source_fps=fps,event='matched' if i is not None and j is not None else 'missed' if i is not None else 'extra',reference_frame=t[i]['frame'] if i is not None else '',predicted_frame=a[j]['frame'] if j is not None else '',manual_label=t[i]['label'] if i is not None else '',model_label=a[j]['label'] if j is not None else ''))
            bymatch[yt]=summarize(counts);matches[yt]=dict(clips=len(results),match=results[0]['video'].rsplit('_',2)[0]);clipcount+=len(results)
    result=dict(clips=clipcount,matches=matches,checkpoint_sha256=hashlib.sha256((cache/'f3ed.pt').read_bytes()).hexdigest(),by_tolerance_ms={k:summarize(v) for k,v in totals.items()},per_match_160ms=bymatch)
    dump(out/'pixel-audit.json',result)
    print(clipcount,summarize(totals[160]))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cache',type=Path);p.add_argument('--predictions',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--per-match',type=int,default=12)
    a=p.parse_args();build(a.cache,a.predictions,a.output,a.per_match)
