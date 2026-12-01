"""Create a deterministic, offline research bundle from published evidence."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from common import DATA, ROOT

def build(folder,output):
    # Include the original computed tables and checks, without source movies,
    # research weights, local working files or duplicated web indexes.
    payload={}
    for p in sorted(folder.iterdir()):
        if p.is_file() and (p.name.endswith('.csv.gz') or p.name.endswith('-audit.json') or p.name in ('paper-replication.json','deep-middle-points.json','passing-examples.json')):
            payload['data/'+p.name]=p.read_bytes()
    if 'data/chart-decisions.csv.gz' not in payload:raise ValueError('Fetch the pinned v0.1.0 chart extract before packaging.')
    for p in sorted((ROOT/'annotations').glob('*.csv')):payload['annotations/'+p.name]=p.read_bytes()
    payload['src/ask.py']=(ROOT/'src/ask.py').read_bytes();payload['src/common.py']=(ROOT/'src/common.py').read_bytes()
    payload['DATA-DICTIONARY.md']=(ROOT/'DATA-DICTIONARY.md').read_bytes()
    payload['PROJECT-LICENSE.txt']=(ROOT/'LICENSE').read_bytes();payload['PROJECT-README.md']=(ROOT/'README.md').read_bytes()
    payload['README.txt']=('Open Tennis Decisions\n\nRun offline with Python 3 from this extracted folder:\n'
        '  python3 src/ask.py short-approach --data data\n'
        '  python3 src/ask.py short-attack --score break-point --data data\n'
        '  python3 src/ask.py drop-reply --player "Rafael Nadal" --by direction --data data\n'
        'The CSV files are individually gzip-compressed. Study and source details are in PROJECT-README.md.\n'
        'Chart rows and chart-derived data credit Jeff Sackmann and the volunteer Tennis Abstract Match Charting Project. '
        'They carry CC BY-NC-SA 4.0. Original project code carries MIT. Other source owners retain their respective terms.\n'
        'Verify every file with: shasum -a 256 -c CHECKSUMS.sha256\n'
        'Code: https://github.com/jerryshi042003/open-tennis-decisions\n').encode()
    payload['CHECKSUMS.sha256']=''.join(hashlib.sha256(content).hexdigest()+'  '+name+'\n' for name,content in sorted(payload.items())).encode()
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'w') as f:
        for name,content in sorted(payload.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16
            info.compress_type=zipfile.ZIP_STORED if name.endswith('.gz') else zipfile.ZIP_DEFLATED
            f.writestr(info,content)
    print(len(payload),'files',output.stat().st_size,'bytes',hashlib.sha256(output.read_bytes()).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--data',type=Path,default=DATA)
    args=p.parse_args();build(args.data,args.output)
