"""Build the display pairs from the published case selection and reply measurements."""
import argparse,csv,gzip,json
from common import DATA,dump
from pathlib import Path
from statistics import median

def build(folder):
    with gzip.open(folder/'passing-replies.csv.gz','rt') as f:
        source={(r['match'],int(r['point']),int(r['shot'])):r for r in csv.DictReader(f)}
    data=json.loads((folder/'passing-angle-audit.json').read_text())
    result=[]
    fields=('corner_angle','reply_from_center','reply_height','next_hitter_displacement')
    differences={name:[] for name in fields}
    for pair in data['case_controls']:
        case=source[tuple(pair['case'])]
        comparators=[(source[tuple(c['key'])],c['distance']) for c in pair['controls']]
        for field in fields:
            values=[float(row[field]) for row,_ in comparators if row[field]]
            if values and case[field]:
                differences[field].append(float(case[field])-median(values))
        # The closest available case with a recorded receiver contact can be drawn.
        control=next(((r,d) for r,d in comparators if r['corner_angle']),None)
        if not control or not case['corner_angle']:continue
        result.append(dict(deep=case,side=control[0],distance=control[1],eligible_controls=len(comparators)))
    result.sort(key=lambda pair:(pair['deep']['hitter']!='Ons Jabeur',pair['deep']['match'],int(pair['deep']['point'])))
    dump(folder/'passing-examples.json',result)
    audit={name:dict(comparable_cases=len(values),
                     deep_middle_lower=sum(v<0 for v in values),
                     equal=sum(v==0 for v in values),
                     median_difference=round(median(values),4) if values else None)
           for name,values in differences.items()}
    audit['comparison']='one contrast per deep-middle approach against its own median among available matched side approaches; a control can contribute to more than one case'
    dump(folder/'paired-passing-audit.json',audit)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=DATA);a=p.parse_args();build(a.data)
