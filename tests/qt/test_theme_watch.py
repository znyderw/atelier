"""The interface follows the active Omarchy theme without polling."""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
    from atelier.theme_watch import ThemeColors, read_palette
    AVAILABLE = True
except ImportError:
    AVAILABLE = False

TOML = '"accent" = "#E48181"\n"background" = "#180e0e"\n"foreground" = "#ebe5e5"\n"name" = "not a color"\n"muted" = "nope"\n'


def wait_for(predicate, ms=3000):
    loop = QEventLoop(); timer = QTimer(); timer.setInterval(20)
    timer.timeout.connect(lambda: predicate() and loop.quit()); timer.start()
    QTimer.singleShot(ms, loop.quit); loop.exec(); timer.stop()
    return predicate()


@unittest.skipUnless(AVAILABLE, 'PySide6 unavailable')
class ThemeWatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / 'theme').mkdir()

    def test_reads_only_hex_colors(self):
        (self.tmp / 'theme/colors.toml').write_text(TOML)
        self.assertEqual(read_palette(self.tmp / 'theme/colors.toml'),
                         {'accent': '#e48181', 'background': '#180e0e', 'foreground': '#ebe5e5'})

    def test_missing_broken_or_huge_file_gives_nothing(self):
        self.assertEqual(read_palette(self.tmp / 'theme/colors.toml'), {})
        (self.tmp / 'theme/colors.toml').write_text('this is = = not toml')
        self.assertEqual(read_palette(self.tmp / 'theme/colors.toml'), {})
        (self.tmp / 'theme/colors.toml').write_text('"accent" = "#000000"\n' + '#' * 70000)
        self.assertEqual(read_palette(self.tmp / 'theme/colors.toml'), {})

    def test_follows_a_theme_switch(self):
        (self.tmp / 'theme/colors.toml').write_text(TOML)
        colors = ThemeColors(self.tmp)
        self.assertEqual(colors.palette['accent'], '#e48181')
        changes = []
        colors.paletteChanged.connect(lambda: changes.append(1))
        # Omarchy swaps the whole folder on a theme change.
        shutil.rmtree(self.tmp / 'theme'); (self.tmp / 'theme').mkdir()
        (self.tmp / 'theme/colors.toml').write_text(TOML.replace('#E48181', '#81e4c0'))
        self.assertTrue(wait_for(lambda: colors.palette.get('accent') == '#81e4c0'))
        # And it still watches the new folder afterwards.
        (self.tmp / 'theme/colors.toml').write_text(TOML.replace('#E48181', '#8187e4'))
        self.assertTrue(wait_for(lambda: colors.palette.get('accent') == '#8187e4'))
        self.assertGreaterEqual(len(changes), 2)


if __name__ == '__main__':
    unittest.main()
