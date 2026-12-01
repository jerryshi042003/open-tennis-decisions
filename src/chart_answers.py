"""Build question responses from the public attributed charting rows."""
import argparse
import csv
import gzip
from pathlib import Path
from counts import CountBook
from common import DATA

def family(shot):
    if 'drop' in shot:return 'Drop shot'
    if 'half-volley' in shot:return 'Half-volley'
    if 'swinging volley' in shot:return 'Swinging volley'
    if 'volley' in shot:return 'Volley'
    if 'slice' in shot:return 'Slice or chip'
    if 'lob' in shot:return 'Lob'
    if 'overhead' in shot or 'smash' in shot:return 'Overhead'
    if 'groundstroke' in shot:return 'Groundstroke'
    return 'Other or unknown'

def build(data, output):
    book=CountBook()
    with gzip.open(data/'chart-decisions.csv.gz','rt') as file:
        for r in csv.DictReader(file):
            roles=set(r['situations'].split('|'));target=r['target'].capitalize();path=r['path'].replace('-',' ').capitalize()
            def add(key,choice):book.record(key,r['match_id'],r['player'],choice,r['point_won'])
            if 'approach' in roles:
                add('chart_approach',target);add('approach_stroke',family(r['type']))
                add('approach_followup',r['next_wing'].capitalize()+' reply' if r['next_wing'] else 'No coded reply wing')
            if 'short_return' in roles:
                add('short_return',target);add('short_return_net','Marked approach' if r['approach']=='1' else 'No approach marked')
            if 'short_return_approach' in roles:
                add('short_return_approach',target)
                add('short_return_line',target+' → '+(r['next_wing']+' reply' if r['next_wing'] else 'no coded reply wing'))
            if 'drop_reply' in roles:
                add('drop_reply',path);add('drop_reply_type',family(r['type']))
            if 'drop' in roles:
                add('drop_direction',path);add('drop_target',target)
            if 'approach_reply' in roles:
                add('pass_choice',family(r['type']));add('pass_direction',path)
    book.write(output/'questions')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=DATA);p.add_argument('--output',type=Path,default=DATA)
    a=p.parse_args();build(a.data,a.output)
