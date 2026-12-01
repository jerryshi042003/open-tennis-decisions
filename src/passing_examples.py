"""Build the display pairs from the published case selection and reply measurements."""
import argparse,csv,gzip,json
from common import DATA,dump
from pathlib import Path

def build(folder):
    with gzip.open(folder/'passing-replies.csv.gz','rt') as f:
        source={(r['match'],int(r['point']),int(r['shot'])):r for r in csv.DictReader(f)}
    data=json.loads((folder/'passing-angle-audit.json').read_text())
    result=[]
    for pair in data['case_controls']:
        case=source[tuple(pair['case'])]
        comparators=[(source[tuple(c['key'])],c['distance']) for c in pair['controls']]
        # The closest available case with a recorded receiver contact can be drawn.
        control=next(((r,d) for r,d in comparators if r['corner_angle']),None)
        if not control or not case['corner_angle']:continue
        result.append(dict(deep=case,side=control[0],distance=control[1],eligible_controls=len(comparators)))
    result.sort(key=lambda pair:(pair['deep']['hitter']!='Ons Jabeur',pair['deep']['match'],int(pair['deep']['point'])))
    dump(folder/'passing-examples.json',result)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=DATA);a=p.parse_args();build(a.data)
