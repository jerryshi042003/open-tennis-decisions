"""Shared paths and lossless input/output for the public build."""
import csv
import gzip
import io
import json
import unicodedata
from contextlib import contextmanager
from pathlib import Path

MCP_SHA = '1813a1309b7ed7ebf1c7e884b32bf675d00e4edf'
TRACK_SHA = '981c81204ffe846d1cfdedca1b61eb616511bfd4'
F3_SHA = '04c6013d0aab13a3f92be58aed958becbcac392d'
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs' / 'data'

def read_csv(path):
    with open(path, encoding='utf-8-sig', newline='') as file:
        yield from csv.DictReader(file)

@contextmanager
def gz_writer(path, fields):
    """Omit wall time and filename from the gzip header for repeatable bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    with temp.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0, compresslevel=6) as gz:
        with io.TextIOWrapper(gz, encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
            writer.writeheader()
            yield writer
    temp.replace(path)

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False)+'\n')
    temp.replace(path)

def ascii_key(name):
    return ''.join(c for c in unicodedata.normalize('NFKD', name.lower()) if c.isascii() and c.isalnum())
