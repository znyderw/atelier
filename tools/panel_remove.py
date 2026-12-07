#!/usr/bin/env python3
"""Removes the retired Atelier bar panel plugin, reversibly (backup + restore)."""
import json
from datetime import datetime
from pathlib import Path
import shutil
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atelier.core import AtelierError, Paths, atomic_json, run, lock
from background_switch import _layout

PANEL_ID='io.github.znyderw.atelier'


def _is_panel(entry): return (entry.get('id') if isinstance(entry,dict) else entry)==PANEL_ID


def _without_panel(layout):
    if not isinstance(layout,dict): return layout
    return {k:([e for e in v if not _is_panel(e)] if isinstance(v,list) else v) for k,v in layout.items()}


def _has_panel(layout):
    return isinstance(layout,dict) and any(isinstance(v,list) and any(_is_panel(e) for e in v) for v in layout.values())


def _set_layout(paths, layout):
    data=json.loads(paths.shell_json.read_text())
    data.setdefault('bar',{})['layout']=layout
    atomic_json(paths.shell_json,data)


def remove(paths, runner=run):
    plugin=paths.plugins/PANEL_ID
    before=_layout(paths.shell_json)
    if not _has_panel(before) and not plugin.exists() and not plugin.is_symlink():
        return {'backup':None,'already':True}
    if plugin.is_symlink(): raise AtelierError('A pasta do plugin do painel é um link simbólico; remova-a manualmente: '+str(plugin))
    backup=paths.data/'backups'/('panel-remove-'+datetime.now().strftime('%Y%m%dT%H%M%S'))
    try:
        backup.mkdir(parents=True)
        if paths.shell_json.exists(): shutil.copy2(paths.shell_json,backup/'shell.json')
    except OSError as exc: raise AtelierError('Não foi possível criar o backup: '+str(exc)) from exc
    wanted=_without_panel(before)
    runner(['omarchy','plugin','disable',PANEL_ID])
    after=_layout(paths.shell_json)
    if wanted is not None and after!=wanted:
        _set_layout(paths,wanted)
    if plugin.exists():
        try: shutil.move(str(plugin),str(backup/PANEL_ID))
        except OSError as exc: raise AtelierError('Não foi possível mover o plugin do painel: '+str(exc)) from exc
    (paths.cache/'panel-index.json').unlink(missing_ok=True)
    return {'backup':str(backup)}


def restore(paths, backup, runner=run):
    backup=Path(backup)
    saved=backup/'shell.json'
    if not backup.is_dir() or not saved.is_file(): raise AtelierError('Backup inválido: '+str(backup))
    plugin=paths.plugins/PANEL_ID
    stored=backup/PANEL_ID
    if stored.is_dir():
        if plugin.exists() or plugin.is_symlink(): raise AtelierError('O plugin do painel já existe em '+str(plugin))
        plugin.parent.mkdir(parents=True,exist_ok=True)
        shutil.move(str(stored),str(plugin))
    # Only the bar layout comes back from the backup; later shell.json changes
    # (other plugins, settings) are kept. The file is copied aside first.
    try: layout=json.loads(saved.read_text())['bar']['layout']
    except (OSError,ValueError,KeyError,TypeError): raise AtelierError('Backup sem layout da barra: '+str(saved))
    if paths.shell_json.is_file(): shutil.copy2(paths.shell_json,backup/'shell.json.before-restore')
    try: data=json.loads(paths.shell_json.read_text())
    except (OSError,ValueError): data={}
    data.setdefault('bar',{})['layout']=layout
    atomic_json(paths.shell_json,data)
    runner(['omarchy','plugin','enable',PANEL_ID])
    return {'restored':str(backup)}


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if not (argv==['remove'] or (len(argv)==2 and argv[0]=='restore')):
        print('uso: panel_remove.py remove | restore <dir-de-backup>',file=sys.stderr); return 2
    paths=Paths()
    try:
        with lock(paths.data/'panel-remove.lock'):
            result=remove(paths) if argv[0]=='remove' else restore(paths,argv[1])
    except AtelierError as exc:
        print(str(exc),file=sys.stderr); return 1
    print(json.dumps(result,ensure_ascii=False)); return 0

if __name__=='__main__': raise SystemExit(main())
