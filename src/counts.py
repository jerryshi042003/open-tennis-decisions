"""Lossless per-match, per-player counts for each question, plus a small first-load answer."""
from collections import defaultdict
import gzip
import json
from common import dump

class CountBook:
    def __init__(self):
        self.groups=defaultdict(dict)

    def record(self, question, match, player, choice, won):
        row=self.groups[question].setdefault((match,player),{})
        totals=row.setdefault(choice,[0,0])
        totals[0]+=1;totals[1]+=int(won)

    def write(self,folder):
        folder.mkdir(parents=True,exist_ok=True)
        for question,groups in self.groups.items():
            players=sorted({p for _,p in groups});matches=sorted({m for m,_ in groups})
            choices=sorted({opt for row in groups.values() for opt in row})
            pi={v:i for i,v in enumerate(players)};mi={v:i for i,v in enumerate(matches)}
            totals={opt:[0,0] for opt in choices};rows=[]
            for (m,p),counts in sorted(groups.items()):
                line=[mi[m],pi[p]]
                for j,opt in enumerate(choices):
                    if opt not in counts:continue
                    n,w=counts[opt];line.extend([j,n,w]);totals[opt][0]+=n;totals[opt][1]+=w
                rows.append(line)
            data=dict(players=players,matches=matches,choices=choices,rows=rows)
            payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
            (folder/(question+'.json.gz')).write_bytes(gzip.compress(payload,compresslevel=7,mtime=0))
            dump(folder/(question+'.json'),dict(matches=len(matches),players=len(players),totals=totals))
