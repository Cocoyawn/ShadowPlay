"""Read a coherent published layer snapshot. No third-party dependency.
Call repeatedly from a consumer. PNG payloads retain alpha; mask is opaque black/white.
"""
import json
from pathlib import Path
import time

def read_latest(run_directory,retries=3):
    root=Path(run_directory).resolve()
    for attempt in range(retries):
        try:
            manifest=json.loads((root/'latest.json').read_text(encoding='utf-8'))
            images={}
            for name,relative in manifest['layers'].items():
                path=(root/relative).resolve()
                if not path.is_relative_to(root):raise ValueError('layer path escapes output directory')
                images[name]=path.read_bytes()
            return manifest,images
        except (FileNotFoundError,json.JSONDecodeError):
            # The writer retains only its newest two snapshots; slow readers can retry.
            if attempt+1==retries:raise
            time.sleep(.01)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('run_directory');a=p.parse_args()
    meta,images=read_latest(a.run_directory)
    print(json.dumps(meta,ensure_ascii=False,indent=2))
    print({k:len(v) for k,v in images.items()})
