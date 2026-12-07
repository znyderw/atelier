"""Index v2: the only file the wallpaper selector (background plugin) reads (~/.cache/atelier/index.json)."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import time
import unicodedata
from .core import AtelierError, Desktop, Library, Store, atomic_json, lock, read_json
from .recent import load_recent
from .thumbnails import ThumbnailCache
from .weight import WeightStore, level, weights_path

TAG_NAMES = {'Abstract': 'abstrato', 'Animal': 'animais', 'Anime': 'anime', 'Cartoon': 'cartoon',
             'CGI': 'cgi', 'Cyberpunk': 'cyberpunk', 'Fantasy': 'fantasia', 'Game': 'games',
             'Girls': 'pessoas', 'Guys': 'pessoas', 'Landscape': 'paisagens', 'Medieval': 'medieval',
             'Memes': 'memes', 'MMD': 'mmd', 'Music': 'música', 'Nature': 'natureza',
             'Pixel art': 'pixel art', 'Relaxing': 'relaxante', 'Retro': 'retrô', 'Sci-Fi': 'ficção científica',
             'Sports': 'esportes', 'Technology': 'tecnologia', 'Television': 'tv', 'Vehicle': 'veículos'}


def index_path(paths): return Path(paths.cache) / 'index.json'


def weight_for(item, weights):
    if item.get('kind') == 'Estático' or not item.get('project'): return None
    entry = weights.get(Path(item['project']).name)
    if not entry: return None
    return {'level': level(entry), 'vram_mib': entry['vram_mib'], 'cpu_pct': entry['cpu_pct'], 'measured': entry.get('measured')}


def anim_for(item):
    """Absolute path of an animated preview (video file or scene GIF) inside the project, else ''."""
    try:
        kind, project = item.get('kind'), item.get('project')
        if kind not in ('Vídeo', 'Cena') or not project: return ''
        root = Path(project).resolve()
        if kind == 'Vídeo':
            name = json.loads((root / 'project.json').read_text()).get('file')
            if not isinstance(name, str) or not name: return ''
            target = (root / name).resolve()
        else:
            target = (root / 'preview.gif').resolve()
        return str(target) if target.is_relative_to(root) and target.is_file() else ''
    except (OSError, ValueError, AttributeError): return ''


def search_text(item):
    parts = [str(item['name'])]
    if item.get('origin') == 'Workshop' and item.get('project'):
        try: tags = json.loads((Path(item['project']) / 'project.json').read_text()).get('tags') or []
        except (OSError, ValueError, AttributeError): tags = []
        for tag in tags:
            if isinstance(tag, str): parts += [tag, TAG_NAMES.get(tag, '')]
    seen, out = set(), []
    for part in parts:
        part = part.lower()
        if part and part not in seen: seen.add(part); out.append(part)
    return ' '.join(out)


def _name_key(item):
    text = unicodedata.normalize('NFKD', str(item['name']))
    return ''.join(c for c in text if not unicodedata.combining(c)).casefold()


def order(items, favorites, recent):
    rank = {}
    for i in recent:
        if i not in rank and any(w['id'] == i for w in items): rank[i] = len(rank)
    def key(item):
        r = rank.get(item['id'])
        return (not favorites.get(item['id']), r is None, r if r is not None else 0, _name_key(item))
    return sorted(items, key=key)


def current_ids(paths, walls, monitors):
    saved = read_json(paths.monitors, {})
    base = str((paths.current / 'background').resolve())
    by_path = {str(Path(w['path']).resolve()): w['id'] for w in walls}
    current = {}
    for name in sorted(set(saved.get('monitors', {})) | {m['name'] for m in monitors}):
        path = saved.get('monitors', {}).get(name, base) if saved.get('base') == base else base
        current[name] = by_path.get(str(Path(path).resolve()), '')
    return current


def build_index(paths, monitors=None, thumbs=None):
    store = Store(paths)
    walls = Library(paths, store).wallpapers()
    if monitors is None: monitors = Desktop(paths, store).monitors()
    if thumbs is None: thumbs = ThumbnailCache(Path(paths.cache) / 'thumbnails')
    favorites = store.load().get('favorites', {})
    recent = load_recent(paths)
    weights = WeightStore(weights_path(paths)).load()
    ordered = order(walls, favorites, recent)
    rank = {}
    for i in recent:
        if i not in rank and any(w['id'] == i for w in walls): rank[i] = len(rank)

    def thumb(w):
        try: return str(thumbs.get(w['path']))
        except (AtelierError, OSError): return w['path']
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as pool:
        thumbed = list(pool.map(thumb, ordered))
    items = [{'id': w['id'], 'name': w['name'], 'origin': w['origin'], 'kind': w['kind'], 'thumb': t,
              'favorite': bool(favorites.get(w['id'])), 'recent': rank.get(w['id']),
              'search': search_text(w), 'weight': weight_for(w, weights), 'anim': anim_for(w)} for w, t in zip(ordered, thumbed)]
    return {'version': 2, 'generated': int(time.time()), 'current': current_ids(paths, walls, monitors), 'items': items}


def write_index(paths):
    target = index_path(paths)
    with lock(Path(paths.cache) / 'index.lock'):
        atomic_json(target, build_index(paths))
    return target
