"""Attach inspected broadcast examples to their reproducible matched position rows."""
import argparse
import csv
import gzip
import json
from pathlib import Path
from common import DATA,dump

SOURCE_CASES=[
('20200124-W-Australian_Open-R32-Caroline_Wozniacki-Ons_Jabeur',100,3,'O2mLrGQ6tto',3088,'Jabeur on a short service return','Wozniacki sliced the return into the service box. Jabeur met it just behind the service line, in the middle, at 1.10 m.','Jabeur drove her forehand deep middle, followed it in and finished the next lob with an overhead.'),
('20200130-M-Australian_Open-SF-Roger_Federer-Novak_Djokovic',181,6,'i29zruv8mKc',5999,'Djokovic facing Federer at net','Federer volleyed short. Djokovic reached the ball wide on the backhand, just behind the baseline.','Djokovic lobbed deep middle and followed the ball in. Federer’s tweener ended in the net.'),
('20210211-W-Australian_Open-R64-Elina_Svitolina-Coco_Gauff',19,9,'8k5BV5yZYK0',537,'Svitolina follows a backhand against Gauff','Gauff had been pulled outside the sideline. Her reply bounced just inside the service line. Svitolina met it 1.18 m high inside the baseline.','Svitolina sent the backhand deep middle and came in. Gauff answered with a backhand. After a volley exchange, Svitolina missed wide and Gauff won the point.'),
('20210220-W-Australian_Open-F-Naomi_Osaka-Jennifer_Brady',19,3,'AnWCIikbiO0',675,'Osaka stepping in after serve','Brady returned the serve short. Osaka moved inside the baseline for her third shot.','Osaka approached to Brady’s forehand side and won the point.'),
('20210221-M-Australian_Open-F-Novak_Djokovic-Daniil_Medvedev',35,7,'MG-RjlqyaJI',1925,'Djokovic inside the baseline','Medvedev’s ball bounced in the service box. Djokovic took it early and had the forward court available.','Djokovic hit a groundstroke toward Medvedev’s forehand side and followed it in. The approach averaged 102 km/h across its bounce.')]
def build(folder):
    with gzip.open(folder/'position-book.csv.gz','rt') as f:
        sought={(m,str(p),str(s)) for m,p,s,*_ in SOURCE_CASES}
        data={(r['match'],r['point'],r['shot']):r for r in csv.DictReader(f) if (r['match'],r['point'],r['shot']) in sought}
    dst=[]
    for mid,p,s,yt,t,title,context,actual in SOURCE_CASES:
        row=data[(mid,str(p),str(s))]
        dst.append(dict(title=title,context=context,actual=actual,record=row,url='https://www.youtube.com/watch?v='+yt+'&t='+str(t)+'s'))
    dump(folder/'style-cases.json',dst)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=DATA);a=p.parse_args();build(a.data)
