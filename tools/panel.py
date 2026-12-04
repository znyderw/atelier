#!/usr/bin/env python3
"""Helper for the Atelier bar panel (test version).

  panel.py index              build ~/.cache/atelier/panel-index.json
  panel.py apply <id> <mon>   apply a library wallpaper on one monitor

The panel reads the index file directly, so opening it never waits for the
library scan; `index` runs in the background and the file updates in place.
"""
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from atelier.core import AtelierError, Paths, Store, Library, Desktop, atomic_json, read_json
from atelier.thumbnails import ThumbnailCache

TAG_NAMES = {'Abstract': 'abstrato', 'Animal': 'animais', 'Anime': 'anime', 'Cartoon': 'cartoon',
             'CGI': 'cgi', 'Cyberpunk': 'cyberpunk', 'Fantasy': 'fantasia', 'Game': 'games',
             'Girls': 'pessoas', 'Guys': 'pessoas', 'Landscape': 'paisagens', 'Medieval': 'medieval',
             'Memes': 'memes', 'MMD': 'mmd', 'Music': 'música', 'Nature': 'natureza',
             'Pixel art': 'pixel art', 'Relaxing': 'relaxante', 'Retro': 'retrô', 'Sci-Fi': 'ficção científica',
             'Sports': 'esportes', 'Technology': 'tecnologia', 'Television': 'tv', 'Vehicle': 'veículos'}


def categories_for(item, paths):
    if item['origin'] == 'Workshop':
        try:
            tags = json.loads((Path(item['project']) / 'project.json').read_text()).get('tags') or []
        except (OSError, ValueError):
            tags = []
        names = [TAG_NAMES.get(t, str(t).lower()) for t in tags if isinstance(t, str)]
        return sorted(set(names)) or ['workshop']
    path = Path(item['path'])
    if path.is_relative_to(paths.data / 'wallpapers'): return ['importados']
    if path.parent.name == 'backgrounds' and path.parent.parent.parent.name == 'themes':
        return ['tema ' + path.parent.parent.name]
    for base in (paths.home / 'Wallpapers', paths.home / 'Pictures/Wallpapers'):
        if path.is_relative_to(base):
            rel = path.relative_to(base).parts
            return [rel[0].lower() if len(rel) > 1 else 'meu pc']
    return ['meu pc']


def build(paths):
    store = Store(paths)
    walls = Library(paths, store).wallpapers()
    thumbs = ThumbnailCache(paths.cache / 'thumbnails')
    favorites = store.load().get('favorites', {})
    items, counts, covers = [], {}, {}
    for w in walls:
        try: thumb = str(thumbs.get(w['path']))
        except (AtelierError, OSError): thumb = w['path']
        cats = categories_for(w, paths)
        if favorites.get(w['id']): cats = ['favoritos'] + cats
        items.append({'id': w['id'], 'name': w['name'][:120], 'origin': w['origin'], 'kind': w['kind'],
                      'thumb': thumb, 'cats': cats})
        for c in cats:
            counts[c] = counts.get(c, 0) + 1
            covers.setdefault(c, thumb)
    order = sorted(counts, key=lambda c: (c != 'favoritos', -counts[c], c))
    saved = read_json(paths.monitors, {})
    base = str((paths.current / 'background').resolve())
    by_path = {str(Path(w['path']).resolve()): w['id'] for w in walls}
    current = {}
    for name in sorted(set(saved.get('monitors', {})) | {m['name'] for m in Desktop(paths, store).monitors()}):
        path = saved.get('monitors', {}).get(name, base) if saved.get('base') == base else base
        current[name] = by_path.get(str(Path(path).resolve()), '')
    return {'version': 1, 'generated': int(time.time()), 'items': items, 'current': current,
            'categories': [{'name': c, 'count': counts[c], 'cover': covers[c]} for c in order]}


def apply(paths, key, monitor):
    if not re.fullmatch(r'[A-Za-z0-9_.:-]+', monitor): raise AtelierError('Monitor inválido.')
    store = Store(paths)
    item = next((w for w in Library(paths, store).wallpapers() if w['id'] == key), None)
    if not item: raise AtelierError('Wallpaper não encontrado.')
    Desktop(paths, store, enabled=True).apply_wallpaper(item, monitor)


def main(argv):
    paths = Paths()
    if argv[1:] == ['index']:
        target = paths.cache / 'panel-index.json'
        atomic_json(target, build(paths)); print(target)
    elif len(argv) == 4 and argv[1] == 'apply':
        apply(paths, argv[2], argv[3])
        atomic_json(paths.cache / 'panel-index.json', build(paths))
    else:
        raise AtelierError('uso: panel.py index | apply <id> <monitor>')


if __name__ == '__main__':
    try: main(sys.argv)
    except Exception as exc:
        print(str(exc), file=sys.stderr); raise SystemExit(1)
