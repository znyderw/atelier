"""The active Omarchy theme's colors, for the interface to follow.

Reads ~/.local/state/omarchy/current/theme/colors.toml once, then again only
when Omarchy swaps the theme (a file-system event, debounced). Nothing polls.
"""
import re
import tomllib
from pathlib import Path

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QTimer, Signal

HEX = re.compile(r'#[0-9a-fA-F]{6}')
LIMIT = 64 * 1024


def read_palette(path):
    """Color roles from a colors.toml; {} when missing, too big or unreadable."""
    try:
        path = Path(path)
        if path.stat().st_size > LIMIT: return {}
        data = tomllib.loads(path.read_text())
    except (OSError, ValueError, UnicodeDecodeError):
        return {}
    return {str(k): v.lower() for k, v in data.items() if isinstance(v, str) and HEX.fullmatch(v)}


class ThemeColors(QObject):
    paletteChanged = Signal()

    def __init__(self, current, parent=None):
        super().__init__(parent)
        self._current = Path(current)
        self._palette = {}
        self._watcher = QFileSystemWatcher(self)
        self._timer = QTimer(self, singleShot=True, interval=250)
        self._timer.timeout.connect(self.reload)
        self._watcher.directoryChanged.connect(lambda _: self._timer.start())
        self._watcher.fileChanged.connect(lambda _: self._timer.start())
        self.reload()

    @property
    def colors_file(self):
        return self._current / 'theme' / 'colors.toml'

    def _watch(self):
        # Omarchy replaces the theme folder on a switch, so the watch is re-armed each time.
        old = self._watcher.files() + self._watcher.directories()
        if old: self._watcher.removePaths(old)
        wanted = [p for p in (self._current, self._current / 'theme', self.colors_file) if p.exists()]
        if wanted: self._watcher.addPaths([str(p) for p in wanted])

    def reload(self):
        palette = read_palette(self.colors_file)
        self._watch()
        if palette != self._palette:
            self._palette = palette
            self.paletteChanged.emit()

    def _get(self):
        return self._palette

    palette = Property('QVariantMap', _get, notify=paletteChanged)
