#!/usr/bin/env python3
"""Atomic swap of the Omarchy background plugin with automatic rollback."""
import json
from datetime import datetime
from pathlib import Path
import shutil
import tempfile
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atelier.core import AtelierError, Paths, Store, Desktop, atomic_json, run, lock, PER_MONITOR_PLUGIN_ID as OLD_ID, ATELIER_PLUGIN_ID as NEW_ID

WAIT_STEPS=40; WAIT_STEP=.25  # 10 s
REGISTRY_STEPS=20; REGISTRY_STEP=.25  # 5 s


def _known(runner):
    try: data=json.loads(runner(['omarchy','plugin','list','--json']))
    except (AtelierError,ValueError,TypeError): return False
    return isinstance(data,list) and any(isinstance(e,dict) and e.get('id')==NEW_ID for e in data)


def _poll_known(runner, sleep):
    for i in range(REGISTRY_STEPS):
        if _known(runner): return True
        if i<REGISTRY_STEPS-1: sleep(REGISTRY_STEP)
    return False


def ensure_registered(runner, sleep):
    """Make sure the running shell registry knows NEW_ID; rescan once if needed."""
    if _poll_known(runner,sleep): return
    try: runner(['omarchy-shell','shell','rescanPlugins'])
    except AtelierError: pass
    if _poll_known(runner,sleep): return
    raise AtelierError('O Omarchy ainda não reconhece o plugin do Atelier; tente de novo em alguns segundos.')


def install(paths, root=ROOT, runner=run, sleep=time.sleep):
    source=Path(root)/'packaging/background-plugin'
    if not (source/'manifest.json').is_file(): raise AtelierError('Plugin de fundo do Atelier ausente em '+str(source))
    dest=paths.atelier_plugin_dir
    if dest.is_symlink(): raise AtelierError('O destino do plugin é um link simbólico; remova-o manualmente: '+str(dest))
    try:
        dest.parent.mkdir(parents=True,exist_ok=True)
        stage=Path(tempfile.mkdtemp(prefix='.atelier-stage-',dir=dest.parent))
    except OSError as exc: raise AtelierError('Não foi possível preparar a instalação: '+str(exc)) from exc
    try:
        staged=stage/NEW_ID
        shutil.copytree(source,staged)
        try: runner(['omarchy','plugin','validate',str(staged)])
        except AtelierError as exc: raise AtelierError('O plugin de fundo do Atelier não passou na validação: '+str(exc)) from exc
        previous=stage/'previous'
        try:
            if dest.exists(): dest.rename(previous)
            try: staged.rename(dest)
            except OSError:
                if previous.exists(): previous.rename(dest)
                raise
        except OSError as exc: raise AtelierError('Não foi possível instalar o plugin: '+str(exc)) from exc
    finally:
        shutil.rmtree(stage,ignore_errors=True)
    ensure_registered(runner,sleep)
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


def _switch(paths, runner, sleep, off, on, want_engine, skip_off=False):
    """Returns (confirmed, error). Layout is always restored, even on errors."""
    layout=_layout(paths.shell_json)
    error=None
    try:
        if not skip_off:
            try: runner(['omarchy','plugin','disable',off])
            except AtelierError as exc:
                if want_engine: raise  # forward switch: abort, caller rolls back
                error=exc  # rollback: still try to bring the other plugin back
        runner(['omarchy','plugin','enable',on])
        ok=_wait(Desktop(paths,Store(paths),runner=runner),sleep,want_engine)
    except AtelierError as exc:
        ok,error=False,exc
    _restore_layout(paths,layout)
    return ok,error


def _caps(paths, runner):
    return Desktop(paths,Store(paths),runner=runner).capabilities()


def remember(paths, plugin_id):
    paths.background_choice.parent.mkdir(parents=True,exist_ok=True)
    paths.background_choice.write_text(plugin_id+'\n')


def enable(paths, runner=run, sleep=time.sleep):
    if not paths.atelier_plugin_dir.is_dir(): raise AtelierError('Plugin do Atelier não instalado; rode install antes.')
    if paths.plugin_enabled(NEW_ID) and _caps(paths,runner).get('engine')=='supervisor':
        remember(paths,NEW_ID)
        return {'active':NEW_ID,'backup':None,'unchanged':True}
    ensure_registered(runner,sleep)
    backup=None
    if paths.shell_json.exists():
        stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
        backup=paths.shell_json.with_name('shell.json.bak-atelier-bg-'+stamp)
        n=1
        while backup.exists():
            n+=1; backup=paths.shell_json.with_name(f'shell.json.bak-atelier-bg-{stamp}-{n}')
        shutil.copy2(paths.shell_json,backup)
    ok,_=_switch(paths,runner,sleep,OLD_ID,NEW_ID,True,skip_off=not paths.plugin_enabled(OLD_ID))
    if ok:
        remember(paths,NEW_ID)
        return {'active':NEW_ID,'backup':str(backup) if backup else None}
    try: _rollback(paths,runner,sleep,force=True)
    except AtelierError as exc: raise AtelierError('O fundo do Atelier não respondeu e o plugin anterior também não: '+str(exc)) from exc
    raise AtelierError('O fundo do Atelier não respondeu; o plugin anterior foi restaurado.')


def _rollback(paths, runner, sleep, force=False):
    if not force:
        caps=_caps(paths,runner)
        if paths.plugin_enabled(OLD_ID) and caps.get('apply') and caps.get('engine')!='supervisor':
            remember(paths,OLD_ID)
            return {'active':OLD_ID,'unchanged':True}
    ok,error=_switch(paths,runner,sleep,NEW_ID,OLD_ID,False,skip_off=not force and not paths.plugin_enabled(NEW_ID))
    if not ok:
        raise AtelierError('O plugin anterior não confirmou a ponte Atelier após o rollback.'+(' '+str(error) if error else ''))
    remember(paths,OLD_ID)
    return {'active':OLD_ID}


def rollback(paths, runner=run, sleep=time.sleep):
    if not paths.old_plugin_dir.is_dir():
        raise AtelierError('O plugin antigo (per-monitor-background) não está instalado; não há para onde voltar. Cópia guardada em ~/.local/share/atelier/backups.')
    return _rollback(paths,runner,sleep)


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
