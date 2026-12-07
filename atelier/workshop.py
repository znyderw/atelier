"""Steam Workshop client for the Explorar page (Wallpaper Engine, appid 431960)."""
import json
from http.client import HTTPException
import re
import socket
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from .core import AtelierError

URL = 'https://api.steampowered.com/IPublishedFileService/QueryFiles/v1/'
LIMIT = 2 * 1024 * 1024
SORTS = {'populares': 3, 'recentes': 1, 'votados': 0}
SKIP_TAGS = {'scene', 'video', 'web', 'application', 'wallpaper', 'everyone', 'questionable', 'mature'}
RESOLUTION = re.compile(r'(\d{3,5}) ?x ?(\d{3,5})')
NETWORK = 'não foi possível falar com a steam.'


class WorkshopError(AtelierError):
    def __init__(self, message, code='error'):
        super().__init__(message); self.code = code


def load_key(paths):
    try: key = (paths.home / '.config/atelier/steam-api-key').read_text().strip()
    except (OSError, UnicodeError): key = ''
    if not key: raise WorkshopError('sem chave da steam.', code='nokey')
    return key


def _params(key, sort, kind, text, cursor, anime=False):
    text = str(text or '').strip()[:100]
    params = [('key', key), ('appid', 431960), ('numperpage', 24), ('return_tags', 'true'), ('cursor', cursor),
              ('match_all_tags', 'true'), ('requiredtags[0]', 'Everyone')]
    if text: params += [('query_type', 12), ('search_text', text)]
    else:
        params.append(('query_type', SORTS.get(sort, 3)))
        if sort == 'populares': params.append(('days', 30))
    if kind == 'cenas': params.append(('requiredtags[1]', 'Scene'))
    elif kind == 'videos': params.append(('requiredtags[1]', 'Video'))
    excluded = [] if kind in ('cenas', 'videos') else ['Web', 'Application']
    if not anime: excluded += ['Anime', 'Girls']
    params += [(f'excludedtags[{i}]', tag) for i, tag in enumerate(excluded)]
    return params


def _thumb_ok(url):
    parts = urlparse(url)
    return parts.scheme == 'https' and parts.hostname == 'images.steamusercontent.com'


def _clean(raw):
    if not isinstance(raw, dict) or raw.get('result') != 1 or raw.get('banned'): return None
    wid = str(raw.get('publishedfileid', ''))
    thumb = str(raw.get('preview_url', ''))
    if not (wid.isascii() and wid.isdigit()) or not _thumb_ok(thumb): return None
    tags = [str(t.get('tag', '')).strip() for t in raw.get('tags') or [] if isinstance(t, dict)]
    lower = [t.lower() for t in tags]
    if 'everyone' not in lower: return None
    kind = 'cena' if 'scene' in lower else 'vídeo' if 'video' in lower else None
    if not kind: return None
    res = ''; rest = []
    for tag in tags:
        match = RESOLUTION.fullmatch(tag)
        if match: res = res or match.group(1) + 'x' + match.group(2)
        elif tag.lower() not in SKIP_TAGS and tag: rest.append(tag.lower()[:40])
    try: size = int(raw.get('file_size') or 0); subs = int(raw.get('subscriptions') or 0)
    except (TypeError, ValueError): size = subs = 0
    return {'id': 'ws:' + wid, 'wid': wid, 'name': str(raw.get('title', ''))[:160], 'kind': kind, 'thumb': thumb,
            'res': res, 'size': size, 'subs': subs, 'tags': rest[:8]}


def query(key, *, sort='populares', kind='todos', text='', cursor='*', anime=False, opener=None, timeout=10):
    """One page of Workshop results as {'items', 'cursor', 'total'}. Errors never carry the key or URL."""
    opener = opener or urlopen
    request = Request(URL + '?' + urlencode(_params(key, sort, kind, text, cursor, anime)), headers={'User-Agent': 'Atelier'})
    try:
        with opener(request, timeout=timeout) as response:
            final = urlparse(response.geturl())
            if final.scheme != 'https' or final.hostname != 'api.steampowered.com': raise WorkshopError(NETWORK)
            data = response.read(LIMIT + 1)
    except WorkshopError: raise WorkshopError(NETWORK) from None
    except HTTPError as exc:
        if exc.code == 403: raise WorkshopError('a steam recusou a chave.') from None
        if exc.code == 429: raise WorkshopError('muitas buscas seguidas. espere alguns segundos.') from None
        raise WorkshopError(NETWORK) from None
    except (socket.timeout, TimeoutError): raise WorkshopError('a steam não respondeu a tempo.') from None
    except URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            raise WorkshopError('a steam não respondeu a tempo.') from None
        raise WorkshopError(NETWORK) from None
    except (HTTPException, OSError, ValueError): raise WorkshopError(NETWORK) from None
    if len(data) > LIMIT: raise WorkshopError('resposta grande demais.')
    try:
        payload = json.loads(data)['response']
        details = payload.get('publishedfiledetails') or []
        total = int(payload.get('total') or 0)
        if not isinstance(details, list): raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError): raise WorkshopError('resposta inválida da steam.') from None
    next_cursor = payload.get('next_cursor')
    next_cursor = next_cursor if isinstance(next_cursor, str) and next_cursor and next_cursor != cursor else None
    return {'items': [i for i in map(_clean, details) if i], 'cursor': next_cursor, 'total': total}
