from collections.abc import Mapping
from pathlib import Path
import socket

from atelier.core import AtelierError

RELEVANT = frozenset({
    'openwindow', 'closewindow', 'movewindow', 'movewindowv2', 'workspace', 'workspacev2',
    'focusedmon', 'fullscreen', 'changefloatingmode', 'monitoradded', 'monitoraddedv2',
    'monitorremoved', 'monitorremovedv2', 'activespecial', 'activespecialv2', 'minimized', 'pin',
})


def socket_path(env: Mapping[str, str]) -> Path:
    runtime = env.get('XDG_RUNTIME_DIR')
    signature = env.get('HYPRLAND_INSTANCE_SIGNATURE')
    if not runtime or not signature:
        raise AtelierError('Hyprland não encontrado.')
    return Path(runtime) / 'hypr' / signature / '.socket2.sock'


def split_events(buffer: bytes) -> tuple[list[str], bytes]:
    *complete, rest = buffer.split(b'\n')
    names = []
    for line in complete:
        name, sep, _ = line.partition(b'>>')
        if not sep:
            continue
        decoded = name.decode('utf-8', errors='replace')
        if decoded in RELEVANT:
            names.append(decoded)
    return names, rest


def connect(env: Mapping[str, str]) -> socket.socket:
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(str(socket_path(env)))
    except BaseException:
        sock.close()
        raise
    sock.setblocking(False)
    return sock
