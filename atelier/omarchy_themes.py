"""Theme list from omarchy.org/themes and theme installation for the Explorar page."""
import html as htmllib
from http.client import HTTPException
import json
import re
import shutil
import socket
import time
import tomllib
import uuid
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from .core import AtelierError, atomic_json, run

PAGE = 'https://omarchy.org/themes/'
LIMIT = 2 * 1024 * 1024
TTL = 86400
NETWORK = 'não foi possível falar com o omarchy.org.'
REPO = re.compile(r'https://github\.com/[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}')
IMAGE = re.compile(r'/assets/themes/[a-z0-9._-]{1,80}\.webp')
FOLDER = re.compile(r'[a-z0-9_][a-z0-9._+-]*', re.ASCII)
CARD = re.compile(r'<li\b[^>]*>(.*?)</li>', re.S)
HREF = re.compile(r'<a\b[^>]*?\bhref="([^"]*)"', re.S)
SRC = re.compile(r'<img\b[^>]*?\bsrc="([^"]*)"', re.S)
NAME = re.compile(r'<span\b[^>]*>(.*?)</span>', re.S)
HEX = re.compile(r'#[0-9a-fA-F]{6}')


class ThemeListError(AtelierError): pass


def folder_name(repo):
    name = repo.rstrip('/').rsplit('/', 1)[-1].lower()
    name = name.removesuffix('.git').removeprefix('omarchy-').removesuffix('-theme')
    return name if FOLDER.fullmatch(name) else None


def parse_page(html):
    items, seen = [], set()
    for card in CARD.findall(html):
        href, src, name = HREF.search(card), SRC.search(card), NAME.search(card)
        if not (href and src and name): continue
        repo, image = htmllib.unescape(href.group(1)), src.group(1)
        if not (REPO.fullmatch(repo) and IMAGE.fullmatch(image)) or repo in seen: continue
        folder = folder_name(repo)
        label = htmllib.unescape(re.sub(r'<[^>]*>', '', name.group(1))).strip()[:60]
        if not folder or not label: continue
        seen.add(repo)
        items.append({'id': 'th:' + folder, 'folder': folder, 'name': label, 'repo': repo, 'thumb': 'https://omarchy.org' + image})
    if not items: raise ThemeListError('não foi possível ler a lista de temas.')
    return items


def _fetch(opener, timeout=10):
    opener = opener or urlopen
    request = Request(PAGE, headers={'User-Agent': 'Atelier'})
    try:
        with opener(request, timeout=timeout) as response:
            final = urlparse(response.geturl())
            if final.scheme != 'https' or final.hostname != 'omarchy.org': raise ThemeListError(NETWORK)
            data = response.read(LIMIT + 1)
    except ThemeListError: raise ThemeListError(NETWORK) from None
    except (socket.timeout, TimeoutError, URLError, HTTPException, OSError, ValueError): raise ThemeListError(NETWORK) from None
    if len(data) > LIMIT: raise ThemeListError('resposta grande demais.')
    try: return data.decode('utf-8')
    except UnicodeError: raise ThemeListError('não foi possível ler a lista de temas.') from None


def _read_cache(path):
    try:
        data = json.loads(path.read_text())
        fetched, items = float(data['fetched']), data['items']
        if not isinstance(items, list): return None
        return fetched, items
    except (OSError, ValueError, KeyError, TypeError): return None


def list_themes(paths, *, refresh=False, opener=None, now=time.time):
    path = paths.home / '.cache/atelier/omarchy-themes.json'
    cached = _read_cache(path)
    if cached and not refresh and 0 <= now() - cached[0] < TTL: return cached[1]
    try: items = parse_page(_fetch(opener))
    except ThemeListError:
        if cached: return cached[1]
        raise
    try: atomic_json(path, {'fetched': now(), 'items': items})
    except OSError: pass
    return items


def installed(paths, folder):
    return (paths.user / folder).exists() or (paths.stock / folder).exists()


def _valid_colors(directory):
    try:
        with (directory / 'colors.toml').open('rb') as stream: data = tomllib.load(stream)
    except (OSError, ValueError): return False
    return all(isinstance(data.get(k), str) and HEX.fullmatch(data[k]) for k in ('background', 'foreground', 'accent'))


def install_theme(paths, repo, *, runner=run):
    folder = folder_name(repo) if isinstance(repo, str) and REPO.fullmatch(repo) else None
    if not folder: raise AtelierError('endereço de tema inválido.')
    if installed(paths, folder): raise AtelierError('esse tema já está instalado.')
    temp = paths.user / ('.atelier-install-' + uuid.uuid4().hex[:8])
    try:
        paths.user.mkdir(parents=True, exist_ok=True)
        try:
            runner(['omarchy-git-url-check', repo])
            runner(['git', 'clone', '--depth', '1', '--', repo, str(temp)], timeout=120)
        except AtelierError: raise AtelierError('não foi possível baixar o tema.') from None
        if not _valid_colors(temp): raise AtelierError('esse repositório não é um tema do omarchy.')
        temp.rename(paths.user / folder)
    except BaseException:
        shutil.rmtree(temp, ignore_errors=True); raise
    return folder
