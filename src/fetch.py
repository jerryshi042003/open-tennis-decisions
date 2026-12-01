"""Acquire the pinned public inputs without downloading match footage."""
import argparse
import subprocess
import time
from urllib.error import HTTPError,URLError
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from common import F3_SHA, MCP_SHA, TRACK_SHA

def fetch_mcp(root):
    dest=root/'mcp'
    dest.mkdir(parents=True,exist_ok=True)
    names=[f'charting-{tour}-{part}.csv' for tour in 'mw' for part in ['matches','points-to-2009','points-2010s','points-2020s','stats-NetPoints']]
    def get(name):
        url=f'https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/{MCP_SHA}/{name}'
        target=dest/name
        for attempt in range(4):
            try:
                with urlopen(url,timeout=120) as response:payload=response.read()
                break
            except (HTTPError,URLError,TimeoutError) as error:
                if attempt==3 or isinstance(error,HTTPError) and error.code not in (429,500,502,503,504):raise
                time.sleep(2**attempt)
        if not payload.startswith(b'match_id,'):raise ValueError(f'Invalid input {url}')
        temp=target.with_suffix('.tmp');temp.write_bytes(payload);temp.replace(target)
    with ThreadPoolExecutor(3) as pool:list(pool.map(get,names))

def clone(root, folder, repo, revision):
    dest=root/folder
    if dest.exists():
        current=subprocess.check_output(['git','-C',str(dest),'rev-parse','HEAD'],text=True).strip()
        if current!=revision:raise RuntimeError(f'{dest} is on {current}, expected {revision}')
        return
    dest.mkdir(parents=True)
    subprocess.run(['git','-C',str(dest),'init','-q'],check=True)
    subprocess.run(['git','-C',str(dest),'fetch','--quiet','--depth','1',f'https://github.com/{repo}.git',revision],check=True)
    subprocess.run(['git','-C',str(dest),'checkout','--quiet','--detach','FETCH_HEAD'],check=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('root',type=Path);parser.add_argument('--only',choices=['mcp','tracking','f3'])
    a=parser.parse_args();a.root.mkdir(parents=True,exist_ok=True)
    if a.only in (None,'mcp'):fetch_mcp(a.root)
    if a.only in (None,'tracking'):clone(a.root,'tracking','ryurko/hawkeye',TRACK_SHA)
    if a.only in (None,'f3'):clone(a.root,'f3','F3Set/F3Set',F3_SHA)
