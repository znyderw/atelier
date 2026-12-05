#!/usr/bin/env python3
"""Entry point for the scene supervisor run by the Omarchy background plugin.

One process for every monitor; JSON lines on stdin/stdout (see atelier.supervisor).
"""
import json
import os
from pathlib import Path
import shutil
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from atelier.core import AtelierError, Paths, steam_libraries, workshop_items
from atelier.playback_policy import query
from atelier.renderers import RendererPool
from atelier.supervisor import Sampler, Supervisor
from atelier.weight import WeightStore, weights_path


def main():
    p = Paths()
    renderer = os.environ.get('ATELIER_RENDERER') or shutil.which('linux-wallpaperengine')
    if not renderer:
        raise AtelierError('linux-wallpaperengine ausente.')
    assets = next((library / 'steamapps/common/wallpaper_engine/assets'
                   for library in steam_libraries(p)
                   if (library / 'steamapps/common/wallpaper_engine/assets').is_dir()), None)
    if not assets:
        raise AtelierError('Assets do Wallpaper Engine não encontrados.')
    pool = RendererPool(renderer, assets, p.home / '.local/state/omarchy/wallpaper-engine',
                        p.home / '.local/state/atelier/renderers')
    supervisor = Supervisor(pool, query, p.cache, sys.stdout,
                            projects=lambda: {item['project'] for item in workshop_items(p)},
                            sampler=Sampler(WeightStore(weights_path(p))))
    return supervisor.run(sys.stdin.fileno(), os.environ)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except AtelierError as exc:  # configuration: tell the shell, which notifies once
        print(json.dumps({'error': str(exc)}, ensure_ascii=False), flush=True)
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
