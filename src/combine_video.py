"""Combine per-match results from the every-clip workflow and verify the row counts."""
import argparse
import csv
import gzip
import json
from collections import Counter
from pathlib import Path
from common import DATA,dump,gz_writer

def combine(root,out):
    groups={};totals=Counter();outside=Counter();rows=[];meta=None
    for file in sorted(root.glob('*/external-model-audit.json')):
        d=json.loads(file.read_text());key,=d['matches'];match=d['matches'][key];counts=match['counts']
        if key in groups or counts['clips']!=match['available_clips']:raise ValueError('Partial or duplicate match '+key)
        groups[key]=match;totals.update(counts)
        if not set(match['split_in_f3set'])&{'train','val'}:outside.update(counts)
        ids=(d['source_revision'],d['weights_sha256'],d['tolerance_ms'])
        if meta and meta!=ids:raise ValueError('Input version changed')
        meta=ids
        with gzip.open(file.parent/'external-model-pairs.csv.gz','rt') as f:
            part=list(csv.DictReader(f));assert len(part)==counts['timed'];rows.extend(part)
    if len(groups)!=6:raise ValueError('Need all six per-match outputs')
    with gz_writer(out/'all-clips-matched-events.csv.gz',list(rows[0])) as w:w.writerows(rows)
    def rates(c):
        return dict(contact_recall=c['timed']/c['manual'],contact_precision=c['timed']/c['predicted'],wing_conditional_on_match=c['correct_wing']/c['known_wing'],slice_recall=c['correct_slice']/c['true_slices'],slice_precision=c['correct_slice']/c['predicted_slices'])
    dump(out/'all-clips-audit.json',dict(source_revision=meta[0],weights_sha256=meta[1],tolerance_ms=meta[2],total=totals,rates=rates(totals),matches=groups,no_f3_training_match_overlap=dict(counts=outside,rates=rates(outside))))
    print(dict(totals),rates(totals),dict(outside),rates(outside))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('workflow_artifacts',type=Path);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();combine(a.workflow_artifacts,a.output)
