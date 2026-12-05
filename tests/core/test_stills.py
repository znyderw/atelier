import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import AtelierError
from atelier.stills import still_for, still_path


class StillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root / 'cache'
        self.project = self.root / 'ws' / '9'
        self.project.mkdir(parents=True)

    def meta(self, preview):
        (self.project / 'project.json').write_text(json.dumps({'preview': preview}))

    def test_path(self):
        self.assertEqual(still_path(self.cache, self.project), self.cache / 'scene-stills' / '9.png')

    def test_still_prefers_capture_then_preview(self):
        self.meta('p.jpg')
        (self.project / 'p.jpg').write_bytes(b'x')
        self.assertEqual(still_for(self.cache, self.project), (self.project / 'p.jpg').resolve())
        capture = still_path(self.cache, self.project)
        capture.parent.mkdir(parents=True)
        capture.write_bytes(b'')
        self.assertEqual(still_for(self.cache, self.project), (self.project / 'p.jpg').resolve())
        capture.write_bytes(b'png')
        self.assertEqual(still_for(self.cache, self.project), capture)

    def test_still_rejects_preview_outside_project(self):
        (self.root / 'ws' / 'x.jpg').write_bytes(b'x')
        self.meta('../x.jpg')
        with self.assertRaises(AtelierError):
            still_for(self.cache, self.project)

    def test_rejects_missing_or_bad_extension(self):
        self.meta('p.txt')
        (self.project / 'p.txt').write_bytes(b'x')
        with self.assertRaises(AtelierError):
            still_for(self.cache, self.project)
        self.meta('gone.jpg')
        with self.assertRaises(AtelierError):
            still_for(self.cache, self.project)

    def test_default_preview_name(self):
        (self.project / 'project.json').write_text('{}')
        (self.project / 'preview.jpg').write_bytes(b'x')
        self.assertEqual(still_for(self.cache, self.project), (self.project / 'preview.jpg').resolve())
        (self.project / 'project.json').write_text('nope')
        with self.assertRaises(AtelierError):
            still_for(self.cache, self.project)


if __name__ == '__main__':
    unittest.main()
