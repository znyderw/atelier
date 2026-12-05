#!/usr/bin/env python3
"""Atomic swap of the Omarchy background plugin with automatic rollback."""
import json
from datetime import datetime
from pathlib import Path
import shutil
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atelier.core import AtelierError, Paths, Store, Desktop, atomic_json, run, lock, PER_MONITOR_PLUGIN_ID as OLD_ID, ATELIER_PLUGIN_ID as NEW_ID

WAIT_STEPS=40; WAIT_STEP=.25  # 10 s


def install(paths, root=ROOT, runner=run):
    source=Path(root)/'packaging/background-plugin'
    if not (source/'manifest.json').is_file(): raise AtelierError('Plugin de fundo do Atelier ausente em '+str(source))
    dest=paths.atelier_plugin_dir
    if dest.exists(): shutil.rmtree(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(source,dest)
    try: runner(['omarchy','plugin','validate',str(dest)])
    except AtelierError as exc: raise AtelierError('O plugin de fundo do Atelier não passou na validação: '+str(exc)) from exc
    return dest


def _layout(path):
    try: return json.loads(Path(path).read_text()).get('bar',{}).get('layout')
    except (OSError,ValueError,AttributeError): return None


def _restore_layout(paths, backup_layout):
    if backup_layout is None or _layout(paths.shell_json)==backup_layout: return
    try: data=json.loads(paths.shell_json.read_text())
    except (OSError,ValueError): return
    data.setdefault('bar',{})['layout']=backup_layout
    atomic_json(paths.shell_json,data)


def _wait(desktop, sleep, want_engine):
    for _ in range(WAIT_STEPS):
        caps=desktop.capabilities()
        if caps.get('apply') and (caps.get('engine')=='supervisor')==want_engine: return True
        sleep(WAIT_STEP)
    return False


def _switch(paths, runner, sleep, off, on, want_engine):
    layout=_layout(paths.shell_json)
    runner(['omarchy','plugin','disable',off])
    runner(['omarchy','plugin','enable',on])
    ok=_wait(Desktop(paths,Store(paths),runner=runner),sleep,want_engine)
    _restore_layout(paths,layout)
    return ok


def enable(paths, runner=run, sleep=time.sleep):
    if not paths.atelier_plugin_dir.is_dir(): raise AtelierError('Plugin do Atelier não instalado; rode install antes.')
    backup=None
    if paths.shell_json.exists():
        backup=paths.shell_json.with_name('shell.json.bak-atelier-bg-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
        shutil.copy2(paths.shell_json,backup)
    if _switch(paths,runner,sleep,OLD_ID,NEW_ID,True):
        return {'active':NEW_ID,'backup':str(backup) if backup else None}
    try: rollback(paths,runner,sleep)
    except AtelierError as exc: raise AtelierError('O fundo do Atelier não respondeu e o plugin anterior também não: '+str(exc)) from exc
    raise AtelierError('O fundo do Atelier não respondeu; o plugin anterior foi restaurado.')


def rollback(paths, runner=run, sleep=time.sleep):
    if not _switch(paths,runner,sleep,NEW_ID,OLD_ID,False):
        raise AtelierError('O plugin anterior não confirmou a ponte Atelier após o rollback.')
    return {'active':OLD_ID}


def status(paths, runner=run):
    caps=Desktop(paths,Store(paths),runner=runner).capabilities()
    return {'active':paths.active_plugin_id,'installed':paths.atelier_plugin_dir.is_dir(),'capabilities':caps}


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if len(argv)!=1 or argv[0] not in ('install','enable','rollback','status'):
        print('uso: background_switch.py install | enable | rollback | status',file=sys.stderr); return 2
    paths=Paths()
    try:
        if argv[0]=='status': result=status(paths)
        else:
            with lock(paths.data/'background-switch.lock'):
                result={'install':lambda:{'installed':str(install(paths))},'enable':lambda:enable(paths),'rollback':lambda:rollback(paths)}[argv[0]]()
    except AtelierError as exc:
        print(str(exc),file=sys.stderr); return 1
    print(json.dumps(result,ensure_ascii=False)); return 0

if __name__=='__main__': raise SystemExit(main())
