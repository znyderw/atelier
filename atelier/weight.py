from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
from .core import AtelierError, atomic_json, read_json

SAMPLE_EVERY=5.0
SAMPLE_WINDOW=30.0
MIN_SAMPLES=3
_PID=re.compile(r'Process ID\s*:\s*(\d+)')
_MEM=re.compile(r'Used GPU Memory\s*:\s*(\d+)\s*MiB')


def parse_pids(text):
    out={};pid=None
    for line in (text or '').splitlines():
        m=_PID.search(line)
        if m:pid=int(m.group(1));continue
        if 'Used GPU Memory' in line:
            m=_MEM.search(line)
            if m and pid is not None:out[pid]=int(m.group(1))
            pid=None
    return out


def process_tree(pid, proc=Path('/proc')):
    proc=Path(proc)
    if not (proc/str(pid)).is_dir():return set()
    seen=set();todo=[pid]
    while todo:
        p=todo.pop()
        if p in seen:continue
        seen.add(p)
        try:tasks=list((proc/str(p)/'task').iterdir())
        except OSError:continue
        for t in tasks:
            try:todo+=[int(x) for x in (t/'children').read_text().split()]
            except (OSError,ValueError):pass
    return seen


def cpu_ticks(pids, proc=Path('/proc')):
    total=0
    for pid in pids:
        try:
            raw=(Path(proc)/str(pid)/'stat').read_text()
            f=raw[raw.rindex(')')+1:].split()
            total+=int(f[11])+int(f[12])
        except (OSError,ValueError,IndexError):pass
    return total


def query_vram(run=subprocess.run):
    try:
        r=run(['nvidia-smi','-q','-d','PIDS'],capture_output=True,text=True,timeout=3)
        return parse_pids(r.stdout)
    except (OSError,subprocess.SubprocessError,ValueError):
        return {}


def level(entry):
    if not entry:return None
    v=entry['vram_mib'];c=entry['cpu_pct']
    if v>700 or c>15:return 'pesado'
    if v>=300 or c>=5:return 'médio'
    return 'leve'


def weights_path(paths):
    return Path(paths.data)/'weights.json'


class WeightStore:
    def __init__(self, path):
        self.path=Path(path)

    def load(self):
        try:data=read_json(self.path,{})
        except AtelierError:return {}
        if not isinstance(data,dict):return {}
        ok=lambda n:isinstance(n,(int,float)) and not isinstance(n,bool)
        return {k:v for k,v in data.items() if isinstance(v,dict) and isinstance(v.get('vram_mib'),int) and not isinstance(v['vram_mib'],bool) and ok(v.get('cpu_pct'))}

    def record(self, project_id, vram_mib, cpu_pct, samples, now=None):
        now=now or datetime.now(timezone.utc)
        data=self.load()
        data[str(project_id)]={'vram_mib':int(vram_mib),'cpu_pct':round(float(cpu_pct),1),'measured':now.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'samples':int(samples)}
        atomic_json(self.path,data)
