"""Online sources for the Explorar page. Downloads only what the user saves."""
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from .core import AtelierError

WALLHAVEN_FULL = re.compile(r'https://w\.wallhaven\.cc/full/[a-z0-9]{2}/(wallhaven-[a-z0-9]{1,12}\.(?:jpg|png))')
LIMIT = 40 * 1024 * 1024


def download_wallhaven(url, dest, opener=None, limit=LIMIT, timeout=20):
    """Fetch one full-size Wallhaven image into `dest`, keeping its original name.

    Only fixed HTTPS URLs on w.wallhaven.cc are accepted, the final URL after
    redirects must stay there, the body must be an image and is capped at
    `limit` bytes. Nothing is left behind on failure.
    """
    match = WALLHAVEN_FULL.fullmatch(str(url))
    if not match: raise AtelierError('Endereço do Wallhaven inválido.')
    opener = opener or urlopen
    dest = Path(dest); dest.mkdir(parents=True, exist_ok=True)
    target = dest / match.group(1)
    handle, temp = tempfile.mkstemp(dir=dest, prefix='.download-')
    try:
        with os.fdopen(handle, 'wb') as out:
            try:
                with opener(Request(url, headers={'User-Agent': 'Atelier'}), timeout=timeout) as response:
                    final = urlparse(response.geturl())
                    if final.scheme != 'https' or final.hostname != 'w.wallhaven.cc':
                        raise AtelierError('O Wallhaven redirecionou para outro endereço.')
                    if not str(response.headers.get('Content-Type', '')).startswith('image/'):
                        raise AtelierError('O Wallhaven não devolveu uma imagem.')
                    size = 0
                    while chunk := response.read(256 * 1024):
                        size += len(chunk)
                        if size > limit: raise AtelierError('Imagem grande demais.')
                        out.write(chunk)
            except OSError as exc:
                raise AtelierError('Falha ao baixar do Wallhaven: ' + str(exc)) from exc
        os.replace(temp, target)
        return target
    finally:
        if os.path.exists(temp): os.unlink(temp)
