"""Most-recently-applied wallpaper ids, newest first."""
from pathlib import Path
from .core import atomic_json, lock, read_json

LIMIT=50

def recent_path(paths): return Path(paths.data)/'recent.json'

def load_recent(paths):
    try: data=read_json(recent_path(paths),[])
    except Exception: return []
    if not isinstance(data,list): return []
    return [i for i in data if isinstance(i,str)][:LIMIT]

def push_recent(paths,item_id):
    with lock(Path(paths.data)/'recent.lock'):
        items=[i for i in load_recent(paths) if i!=item_id]
        atomic_json(recent_path(paths),([item_id]+items)[:LIMIT])
