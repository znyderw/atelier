from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import Library, Paths, Store, atomic_json


class LibraryThemes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name); self.p = Paths(root/'home', root/'stock', root/'data'); self.p.home.mkdir()

    def img(self, path):
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b'x' + path.name.encode()); return path

    def walls(self):
        return {Path(w['path']).name: w for w in Library(self.p, Store(self.p)).wallpapers() if w['origin'] == 'Local'}

    def test_applied_copies_are_not_scanned_and_theme_is_named(self):
        self.img(self.p.stock/'ristretto/backgrounds/1-coffee.jpg')
        self.img(self.p.user/'stella/backgrounds/1-prayer.webp')
        self.img(self.p.user/'atelier-applied-aaa/backgrounds/9-old.webp')
        walls = self.walls()
        self.assertNotIn('9-old.webp', walls)
        self.assertEqual(walls['1-coffee.jpg']['theme'], 'ristretto')
        self.assertEqual(walls['1-prayer.webp']['theme'], 'stella')

    def test_current_theme_images_name_their_origin_or_removed(self):
        self.img(self.p.stock/'ristretto/backgrounds/1-coffee.jpg')
        copy = self.p.user/'atelier-applied-bbb'
        self.img(copy/'backgrounds/1-coffee.jpg'); self.img(copy/'backgrounds/2-orphan.webp')
        atomic_json(copy/'.atelier-owned.json', {'source': 'ristretto', 'schema': 1})
        self.p.current.mkdir(parents=True); (self.p.current/'theme').symlink_to(copy)
        walls = self.walls()
        self.assertEqual(walls['2-orphan.webp']['theme'], '')
        self.assertTrue(walls['2-orphan.webp']['themeRemoved'])
        self.assertEqual(walls['1-coffee.jpg']['theme'], 'ristretto')

    def test_own_folders_have_no_theme(self):
        self.img(self.p.home/'Wallpapers/mine.png')
        w = self.walls()['mine.png']
        self.assertEqual((w['theme'], w['themeRemoved']), ('', False))


if __name__ == '__main__':
    unittest.main()
